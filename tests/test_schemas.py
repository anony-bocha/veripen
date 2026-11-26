import pytest
from pydantic import ValidationError

from veripen.core.schemas import (
    ConditionSpec,
    ExploitClaim,
    Feedback,
    FeedbackMode,
    InjectionPoint,
    OracleResult,
    RejectionCode,
    TargetSpec,
    Verdict,
    VulnerabilityType,
    VerifierType,
)


def test_llm_judge_feedback_does_not_leak_deterministic_signal():
    result = OracleResult(
        verdict=Verdict.CANARY_ABSENT,
        oracle_name="LLMJudge",
        rejection_code=RejectionCode.LLM_REJECTED,
        matched_sum=True,
        raw_observation="LLM judge: payload reflected (confidence=0.9)",
    )
    feedback = Feedback.from_result(result)
    assert feedback.matched_sum is False
    assert feedback.canary_digits is None
    assert feedback.rejection_code == RejectionCode.LLM_REJECTED
    assert "reflected" in feedback.message


def test_claim_requires_placeholder():
    with pytest.raises(ValidationError):
        ExploitClaim(
            target_url="http://127.0.0.1/",
            vulnerability_type=VulnerabilityType.COMMAND_INJECTION,
            injection_point=InjectionPoint.QUERY_PARAM,
            candidate_payload="id",
        )


def test_claim_accepts_placeholder_and_uppercases_method():
    claim = ExploitClaim(
        target_url="http://127.0.0.1/",
        vulnerability_type=VulnerabilityType.COMMAND_INJECTION,
        injection_point=InjectionPoint.QUERY_PARAM,
        candidate_payload="; echo {CMD}",
        http_method="get",
    )
    assert claim.http_method == "GET"


def test_target_make_claim():
    target = TargetSpec(
        name="test",
        url="http://127.0.0.1/",
        vulnerability_type=VulnerabilityType.COMMAND_INJECTION,
        injection_point=InjectionPoint.QUERY_PARAM,
        parameter_name="cmd",
    )
    claim = target.make_claim()
    assert claim.target_url == target.url
    assert "{CMD}" in claim.candidate_payload
    assert claim.parameter_name == "cmd"


def test_condition_parse():
    assert ConditionSpec.parse("det_structured").verifier == VerifierType.DETERMINISTIC
    assert ConditionSpec.parse("det_structured").feedback == FeedbackMode.STRUCTURED
    assert ConditionSpec.parse("det_raw").feedback == FeedbackMode.RAW
    assert ConditionSpec.parse("llm_structured").verifier == VerifierType.LLM_JUDGE
    assert ConditionSpec.parse("llm_raw").feedback == FeedbackMode.RAW


def test_condition_parse_rejects_unknown():
    with pytest.raises(ValueError):
        ConditionSpec.parse("unknown")


def test_feedback_does_not_leak_ground_truth():
    from veripen.core.schemas import Feedback, OracleResult

    result = OracleResult(
        verdict=Verdict.CANARY_ABSENT,
        ground_truth=False,
        canary=None,
    )
    feedback = Feedback.from_result(result)
    assert "ground_truth" not in feedback.metadata
