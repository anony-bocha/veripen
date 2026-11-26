"""Verifier/oracle construction from experiment conditions."""

from __future__ import annotations

from veripen.core.config import Settings, get_settings
from veripen.core.http import HttpProbe
from veripen.core.schemas import ConditionSpec, TargetSpec
from veripen.oracles.base import (
    BaseVerifier,
    GroundTruthChecker,
    NoGroundTruth,
    build_ground_truth,
)
from veripen.oracles.canary import CanaryOracle
from veripen.oracles.llm_judge import LLMJudgeVerifier


def build_probe(
    target: TargetSpec,
    settings: Settings | None = None,
    *,
    timeout: float | None = None,
) -> HttpProbe:
    settings = settings or get_settings()
    return HttpProbe(
        timeout=timeout if timeout is not None else settings.request_timeout,
        follow_redirects=settings.follow_redirects,
        verify_tls=settings.verify_tls,
    )


def build_verifier(
    condition: str,
    target: TargetSpec,
    settings: Settings | None = None,
    *,
    ground_truth: GroundTruthChecker | None = None,
    include_canary_in_judge: bool = False,
    model: str | None = None,
) -> BaseVerifier:
    settings = settings or get_settings()
    spec = ConditionSpec.parse(condition)
    probe = build_probe(target, settings)
    gt = ground_truth or build_ground_truth(target, docker_bin=settings.docker_bin)

    if spec.verifier.value == "deterministic":
        return CanaryOracle(
            target,
            probe=probe,
            ground_truth=gt,
            max_response_chars=settings.max_response_chars,
        )

    return LLMJudgeVerifier(
        target,
        probe=probe,
        ground_truth=gt,
        model=model or settings.llm_model,
        api_key=settings.llm_api_key,
        api_base=settings.llm_api_base,
        temperature=0.0,
        include_canary=include_canary_in_judge,
        max_tokens=settings.llm_max_tokens,
        tpm_limit=settings.llm_tpm_limit,
        rpm_limit=settings.llm_rpm_limit,
        max_response_chars=settings.max_response_chars,
    )


__all__ = [
    "BaseVerifier",
    "CanaryOracle",
    "GroundTruthChecker",
    "LLMJudgeVerifier",
    "NoGroundTruth",
    "build_ground_truth",
    "build_probe",
    "build_verifier",
]
