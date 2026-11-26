"""The deterministic canary oracle (Agent Blue).

This is the core of VeriPen.  It is a pure function of the response buffer and
the expected canary: no LLM, no sampling, no confidence scores.
"""

from __future__ import annotations

from veripen.core.http import HttpProbe, ProbeResponse
from veripen.core.nonces import generate_canary, render_payload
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
from veripen.oracles.base import BaseOracle, GroundTruthChecker


class CanaryOracle(BaseOracle):
    name = "CanaryOracle"

    def __init__(
        self,
        target: TargetSpec,
        *,
        probe: HttpProbe | None = None,
        ground_truth: GroundTruthChecker | None = None,
        response_excerpt_chars: int = 600,
        max_response_chars: int = 8000,
    ) -> None:
        super().__init__(target, ground_truth=ground_truth)
        self.probe = probe or HttpProbe()
        self.response_excerpt_chars = response_excerpt_chars
        self.max_response_chars = max_response_chars

    def prepare(
        self,
        claim: ExploitClaim,
        canary: Canary | None = None,
    ) -> tuple[Canary, RenderedPayload]:
        canary = canary or generate_canary()
        rendered = render_payload(
            claim.candidate_payload,
            canary,
            claim.vulnerability_type,
            encode=self.target.encode_command,
        )
        return canary, rendered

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
                metadata={
                    "target": self.target.name,
                    "request_url": response.request_url,
                    "request_method": response.request_method,
                },
            )

        text = response.text or ""
        header_text = "\n".join(f"{name}: {value}" for name, value in response.headers.items())
        scan_text = f"{header_text}\n{text}" if header_text else text
        scan_text = scan_text[:self.max_response_chars]
        matched = rendered.expected_sum in scan_text
        matched_in_headers = (
            matched
            and rendered.expected_sum not in text
            and rendered.expected_sum in header_text[: self.max_response_chars]
        )
        echo_detected = any(marker and marker in scan_text for marker in rendered.echo_markers)
        http_error = response.status_code is not None and response.status_code >= 500

        if matched:
            verdict = Verdict.VERIFIED
            rejection = None
            action = RecommendedAction.STOP
            location = "response headers" if matched_in_headers else f"{response.content_length}-byte response"
            observation = f"canary sum ({canary.digits} digits) found in {location}"
        elif echo_detected:
            verdict = Verdict.CANARY_ECHO_ONLY
            rejection = RejectionCode.CANARY_ECHO_ONLY
            action = RecommendedAction.MUTATE_ENCODING
            observation = (
                "payload/expression tokens reflected, but the computed canary was absent; "
                "consistent with echo, not execution"
            )
        else:
            verdict = Verdict.CANARY_ABSENT
            rejection = RejectionCode.CANARY_ABSENT
            action = RecommendedAction.BACKTRACK_BRANCH
            observation = "neither the computed canary nor a recognisable echo marker was observed"

        if http_error and not matched:
            observation += f"; HTTP status {response.status_code}"

        ground_truth_result = None
        excerpt = (header_text if matched_in_headers else text)[: self.response_excerpt_chars]

        return OracleResult(
            verdict=verdict,
            oracle_name=self.name,
            rejection_code=rejection,
            recommended_action=action,
            canary=canary,
            response_hash=response.response_hash,
            response_length=response.content_length,
            http_status=response.status_code,
            latency_ms=response.elapsed_ms,
            matched_sum=matched,
            echo_detected=echo_detected,
            ground_truth=None,
            ground_truth_detail=None,
            raw_observation=observation,
            response_excerpt=excerpt,
            metadata={
                "target": self.target.name,
                "target_url": claim.target_url,
                "request_url": response.request_url,
                "request_method": response.request_method,
                "echo_markers": len(rendered.echo_markers),
                "expected_digits": canary.digits,
                "encoded": rendered.encoded,
                "matched_in_headers": matched_in_headers,
            },
        )

    def verify(
        self,
        claim: ExploitClaim,
        canary: Canary | None = None,
    ) -> OracleResult:
        canary, rendered = self.prepare(claim, canary)
        response = self.probe.send(claim, rendered.text)
        return self.evaluate(claim, canary, rendered, response)
