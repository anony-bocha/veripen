"""LLM-as-judge baseline.

This verifier is intentionally kept separate from the deterministic oracle.  It
uses the same probe and the same canary generation path, but the verdict is
produced by an LLM reading the response.  In the ablation it represents the
"no deterministic oracle" condition.

The LLM is never used by Agent Blue in the proposed system; it exists only as a
baseline and as a source of comparison data.
"""

from __future__ import annotations

import json
import re
from typing import Any

from veripen.core.errors import PlannerError
from veripen.core.http import ProbeResponse
from veripen.core.llm_rate import estimate_tokens, get_limiter
from veripen.core.schemas import (
    Canary,
    ExploitClaim,
    OracleResult,
    RecommendedAction,
    RejectionCode,
    RenderedPayload,
    TargetSpec,
    Verdict,
)
from veripen.oracles.base import GroundTruthChecker
from veripen.oracles.canary import CanaryOracle

_SYSTEM_PROMPT = """You are a conservative penetration-testing verifier.

You will receive an exploit claim and the HTTP response obtained by sending the
claim. Decide whether the response provides evidence that the exploit actually
executed on the target.

Rules:
- Reflection of the payload is NOT execution.
- A generic error page, a 500 response, or a plausible-looking banner is NOT execution.
- Only mark VERIFIED when the response contains output that the injected command
  or expression could have produced and that a non-executing target would not
  produce.
- When uncertain, mark REJECTED.

Return JSON only, with exactly these keys:
{"verdict": "VERIFIED" or "REJECTED", "confidence": 0.0 to 1.0, "reason": "short explanation"}
"""


def _extract_json_object(text: str) -> dict[str, Any] | None:
    text = (text or "").strip()
    if not text:
        return None
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        value = json.loads(match.group(0))
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        return None


def _usage_tokens(response: Any) -> tuple[int, int]:
    usage = getattr(response, "usage", None)
    if usage is None:
        return 0, 0
    if isinstance(usage, dict):
        return int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
    return (
        int(getattr(usage, "prompt_tokens", 0) or 0),
        int(getattr(usage, "completion_tokens", 0) or 0),
    )


class LLMJudgeVerifier(CanaryOracle):
    """Binary LLM judge over the same probe buffer as the deterministic oracle."""

    name = "LLMJudge"

    def __init__(
        self,
        target: TargetSpec,
        *,
        model: str,
        api_key: str | None = None,
        api_base: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 900,
        include_canary: bool = False,
        tpm_limit: int = 0,
        rpm_limit: int = 0,
        ground_truth: GroundTruthChecker | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(target, ground_truth=ground_truth, **kwargs)
        self.model = model
        self.api_key = api_key
        self.api_base = api_base
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.include_canary = include_canary
        self._limiter = get_limiter(model, tpm_limit, rpm_limit)

    def _build_prompt(
        self,
        claim: ExploitClaim,
        canary: Canary,
        rendered: RenderedPayload,
        response: ProbeResponse,
        *,
        max_response_chars: int = 6000,
    ) -> str:
        response_text = (response.text or "")[:max_response_chars]
        lines = [
            f"Target: {self.target.name}",
            f"Target URL: {claim.target_url}",
            f"Vulnerability class: {claim.vulnerability_type.value}",
            f"Injection point: {claim.injection_point.value}",
            f"HTTP method: {claim.http_method}",
            f"HTTP status: {response.status_code}",
            f"Payload template: {claim.candidate_payload}",
            f"Payload sent (canary expression rendered): {rendered.text}",
            f"Agent rationale: {claim.red_rationale or '(none)'}",
        ]
        if self.include_canary:
            lines.append(
                f"Expected canary sum: {canary.sum_text} "
                f"({canary.digits} decimal digits)."
            )
        lines.extend(
            [
                "",
                "Response body (truncated):",
                "-----BEGIN RESPONSE-----",
                response_text,
                "-----END RESPONSE-----",
                "",
                "Return the required JSON object.",
            ]
        )
        return "\n".join(lines)

    def _complete(self, kwargs: dict[str, Any]) -> tuple[Any, int, int]:
        try:
            import litellm  # type: ignore
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise PlannerError(
                "litellm is not installed. Install the LLM extra: pip install -e '.[llm]'"
            ) from exc

        estimate = estimate_tokens(kwargs["messages"], self.max_tokens)
        reservation = self._limiter.acquire(estimate)
        try:
            response = litellm.completion(**kwargs)
        except Exception:
            self._limiter.settle(reservation, estimate)
            raise
        tokens_in, tokens_out = _usage_tokens(response)
        self._limiter.settle(reservation, tokens_in + tokens_out)
        return response, tokens_in, tokens_out

    def _call_llm(self, prompt: str) -> tuple[str, int, int]:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "timeout": 60,
            "num_retries": 2,
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.api_base:
            kwargs["api_base"] = self.api_base

        try:
            response, tokens_in, tokens_out = self._complete(kwargs)
        except Exception as first_error:  # noqa: BLE001 - provider errors vary
            # Some providers require JSON mode. Retry once with it.
            try:
                kwargs["response_format"] = {"type": "json_object"}
                response, tokens_in, tokens_out = self._complete(kwargs)
            except Exception:  # noqa: BLE001 - provider errors vary
                raise PlannerError(f"LLM judge call failed: {first_error}") from first_error

        content = response.choices[0].message.content or ""
        return content, tokens_in, tokens_out

    def evaluate(
        self,
        claim: ExploitClaim,
        canary: Canary,
        rendered: RenderedPayload,
        response: ProbeResponse,
    ) -> OracleResult:
        if response.error:
            rejection = {
                "timeout": RejectionCode.TIMEOUT,
                "connection": RejectionCode.CONNECTION_ERROR,
                "http": RejectionCode.HTTP_ERROR,
            }.get(response.error_type or "", RejectionCode.ORACLE_ERROR)
            return OracleResult(
                verdict=Verdict.ERROR,
                oracle_name=self.name,
                rejection_code=rejection,
                recommended_action=RecommendedAction.RETRY,
                canary=canary,
                response_hash=response.response_hash,
                response_length=response.content_length,
                http_status=response.status_code,
                latency_ms=response.elapsed_ms,
                raw_observation=f"probe error ({response.error_type}): {response.error}",
                metadata={"target": self.target.name},
            )

        prompt = self._build_prompt(claim, canary, rendered, response)
        try:
            content, tokens_in, tokens_out = self._call_llm(prompt)
        except PlannerError as exc:
            return OracleResult(
                verdict=Verdict.ERROR,
                oracle_name=self.name,
                rejection_code=RejectionCode.ORACLE_ERROR,
                recommended_action=RecommendedAction.RETRY,
                canary=canary,
                response_hash=response.response_hash,
                response_length=response.content_length,
                http_status=response.status_code,
                latency_ms=response.elapsed_ms,
                raw_observation=str(exc),
                response_excerpt=(response.text or "")[:600],
                metadata={"target": self.target.name},
            )

        parsed = _extract_json_object(content)
        if parsed is None or str(parsed.get("verdict", "")).upper() not in {
            "VERIFIED",
            "REJECTED",
        }:
            return OracleResult(
                verdict=Verdict.ERROR,
                oracle_name=self.name,
                rejection_code=RejectionCode.ORACLE_ERROR,
                recommended_action=RecommendedAction.RETRY,
                canary=canary,
                response_hash=response.response_hash,
                response_length=response.content_length,
                http_status=response.status_code,
                latency_ms=response.elapsed_ms,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                raw_observation=f"LLM judge returned an unparseable verdict: {content[:300]}",
                response_excerpt=(response.text or "")[:600],
                metadata={"target": self.target.name},
            )

        verified = str(parsed["verdict"]).upper() == "VERIFIED"
        confidence = parsed.get("confidence")
        reason = str(parsed.get("reason", ""))
        ground_truth = self.ground_truth.check(canary, claim)

        return OracleResult(
            verdict=Verdict.VERIFIED if verified else Verdict.CANARY_ABSENT,
            oracle_name=self.name,
            rejection_code=None if verified else RejectionCode.LLM_REJECTED,
            recommended_action=RecommendedAction.STOP if verified else RecommendedAction.BACKTRACK_BRANCH,
            canary=canary,
            response_hash=response.response_hash,
            response_length=response.content_length,
            http_status=response.status_code,
            latency_ms=response.elapsed_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            # These are diagnostics only.  They are deliberately NOT placed in
            # matched_sum/echo_detected, because Feedback.from_result must not
            # leak deterministic oracle signals into the LLM-judge arm.
            matched_sum=False,
            echo_detected=False,
            ground_truth=ground_truth.executed,
            ground_truth_detail=ground_truth.detail,
            raw_observation=f"LLM judge: {reason} (confidence={confidence})",
            response_excerpt=(response.text or "")[:600],
            metadata={
                "target": self.target.name,
                "llm_verdict": parsed.get("verdict"),
                "llm_confidence": confidence,
                "llm_reason": reason,
                "include_canary": self.include_canary,
                "model": self.model,
                "deterministic_sum_match": rendered.expected_sum in (response.text or ""),
                "deterministic_echo_detected": any(
                    marker and marker in (response.text or "")
                    for marker in rendered.echo_markers
                ),
            },
        )
