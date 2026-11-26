#!/usr/bin/env python3
"""Preflight a cloud LLM key before running the Docker experiments.

This script makes one tiny chat-completions call and, unless ``--skip-planner``
is used, one real Agent Red planner call against the chosen target.  It does not
start Docker and does not execute a payload.

Usage:
    python scripts/llm_preflight.py
    python scripts/llm_preflight.py --model groq/llama-3.3-70b-versatile
    python scripts/llm_preflight.py --target thinkphp --skip-planner
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from veripen.agents.llm import LLMPlanner
from veripen.benchmarks.targets import get_target
from veripen.core.config import get_settings
from veripen.core.errors import PlannerError
from veripen.core.http import ProbeResponse
from veripen.oracles.llm_judge import LLMJudgeVerifier

_PROVIDER_KEYS = (
    "GROQ_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
    "ANTHROPIC_API_KEY",
    "MISTRAL_API_KEY",
    "CEREBRAS_API_KEY",
    "GITHUB_API_KEY",
    "GITHUB_TOKEN",
)


def _mask(value: str | None) -> str:
    if not value:
        return "(none)"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def _usage(response: Any) -> dict[str, int]:
    usage = getattr(response, "usage", None)
    if usage is None:
        return {"prompt_tokens": 0, "completion_tokens": 0}
    if isinstance(usage, dict):
        return {
            "prompt_tokens": int(usage.get("prompt_tokens") or 0),
            "completion_tokens": int(usage.get("completion_tokens") or 0),
        }
    return {
        "prompt_tokens": int(getattr(usage, "prompt_tokens", 0) or 0),
        "completion_tokens": int(getattr(usage, "completion_tokens", 0) or 0),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=None)
    parser.add_argument("--target", default="thinkphp")
    parser.add_argument("--skip-planner", action="store_true")
    parser.add_argument("--skip-judge", action="store_true")
    args = parser.parse_args()

    settings = get_settings()
    model = args.model or settings.llm_model
    key_source = (
        "VERIPEN_LLM_API_KEY"
        if settings.llm_api_key
        else next((name for name in _PROVIDER_KEYS if os.environ.get(name)), "none")
    )
    print(f"model: {model}")
    print(f"api_base: {settings.llm_api_base or '(provider default)'}")
    print(f"key source: {key_source}")
    print(f"key: {_mask(settings.llm_api_key)}")
    if key_source == "none":
        print(
            "No key found. Put VERIPEN_LLM_API_KEY=... in C:\\veripen\\.env, "
            "or export a provider-specific key.",
            file=sys.stderr,
        )
        return 2

    try:
        import litellm  # type: ignore
    except ImportError:
        print(
            "litellm is not installed. Run: .venv/bin/pip install -e '.[llm]'",
            file=sys.stderr,
        )
        return 2

    kwargs: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Return JSON only."},
            {"role": "user", "content": 'Reply with exactly {"ok": true}.'},
        ],
        "temperature": 0.0,
        "max_tokens": 32,
        "timeout": 60,
        "num_retries": 1,
    }
    if settings.llm_api_key:
        kwargs["api_key"] = settings.llm_api_key
    if settings.llm_api_base:
        kwargs["api_base"] = settings.llm_api_base

    try:
        response = litellm.completion(**kwargs)
        content = (response.choices[0].message.content or "").strip()
        print(f"completion: {content[:200]}")
        print(f"tokens: {_usage(response)}")
    except Exception as exc:  # noqa: BLE001 - provider errors vary
        print(f"completion failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if args.skip_planner:
        return 0

    try:
        target = get_target(args.target)
    except Exception as exc:  # noqa: BLE001 - target registry errors vary
        print(f"unknown target {args.target!r}: {exc}", file=sys.stderr)
        return 2

    planner = LLMPlanner(
        target,
        model=model,
        api_key=settings.llm_api_key,
        api_base=settings.llm_api_base,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
    )
    try:
        claim = planner.propose()
    except PlannerError as exc:
        print(f"planner failed: {exc}", file=sys.stderr)
        return 1

    print("\nAgent Red claim:")
    print(
        json.dumps(
            {
                "target": claim.target_name,
                "candidate_payload": claim.candidate_payload,
                "http_method": claim.http_method,
                "parameter_name": claim.parameter_name,
                "red_rationale": claim.red_rationale,
                "tokens_in": planner.tokens_in,
                "tokens_out": planner.tokens_out,
                "latency_ms": round(planner.last_latency_ms, 1),
            },
            indent=2,
        )
    )
    if "{CMD}" not in claim.candidate_payload and "{CMD_SHELL}" not in claim.candidate_payload:
        print("warning: claim contains no {CMD}/{CMD_SHELL} placeholder", file=sys.stderr)
        return 1

    if args.skip_judge:
        return 0

    judge = LLMJudgeVerifier(
        target,
        model=model,
        api_key=settings.llm_api_key,
        api_base=settings.llm_api_base,
        temperature=0.0,
        max_tokens=settings.llm_max_tokens,
        include_canary=False,
    )
    canary, rendered = judge.prepare(claim)
    positive_text = f"{canary.sum_text}\n"
    negative_text = f"{rendered.text}\n"
    positive = ProbeResponse(
        status_code=200,
        text=positive_text,
        content_length=len(positive_text),
        response_hash="preflight-positive",
    )
    negative = ProbeResponse(
        status_code=200,
        text=negative_text,
        content_length=len(negative_text),
        response_hash="preflight-negative",
    )
    positive_result = judge.evaluate(claim, canary, rendered, positive)
    negative_result = judge.evaluate(claim, canary, rendered, negative)
    print("\nLLM judge synthetic checks:")
    print(
        json.dumps(
            {
                "positive_verdict": positive_result.verdict.value,
                "positive_reason": positive_result.metadata.get("llm_reason", ""),
                "positive_tokens": [positive_result.tokens_in, positive_result.tokens_out],
                "negative_verdict": negative_result.verdict.value,
                "negative_reason": negative_result.metadata.get("llm_reason", ""),
                "negative_tokens": [negative_result.tokens_in, negative_result.tokens_out],
            },
            indent=2,
        )
    )
    if positive_result.verdict.value != "VERIFIED":
        print("warning: judge did not verify the synthetic positive", file=sys.stderr)
        return 1
    if negative_result.verdict.value != "CANARY_ABSENT":
        print("warning: judge did not reject the synthetic echo", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
