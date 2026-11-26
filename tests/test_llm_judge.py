from __future__ import annotations

from veripen.core.http import HttpProbe, ProbeResponse
from veripen.core.schemas import InjectionPoint, TargetSpec, VulnerabilityType, Verdict
from veripen.oracles.base import NoGroundTruth
from veripen.oracles.llm_judge import LLMJudgeVerifier, _extract_json_object


class FakeProbe(HttpProbe):
    def __init__(self, text: str = "some response") -> None:
        super().__init__(timeout=1.0)
        self.text = text

    def send(self, claim, payload):  # type: ignore[no-untyped-def]
        return ProbeResponse(
            status_code=200,
            text=self.text,
            content_length=len(self.text),
            response_hash="hash",
        )


def _target() -> TargetSpec:
    return TargetSpec(
        name="judge-test",
        url="http://127.0.0.1:1/",
        vulnerability_type=VulnerabilityType.COMMAND_INJECTION,
        injection_point=InjectionPoint.QUERY_PARAM,
        parameter_name="cmd",
        ground_truth_mode="none",
    )


def test_extract_json_fenced():
    value = _extract_json_object('```json\n{"verdict": "VERIFIED"}\n```')
    assert value == {"verdict": "VERIFIED"}


def test_llm_judge_verified(monkeypatch):
    verifier = LLMJudgeVerifier(
        _target(),
        probe=FakeProbe("anything"),
        ground_truth=NoGroundTruth(),
        model="fake",
    )
    monkeypatch.setattr(
        verifier,
        "_call_llm",
        lambda prompt: ('{"verdict":"VERIFIED","confidence":0.9,"reason":"ok"}', 10, 5),
    )
    result = verifier.verify(_target().make_claim())
    assert result.verdict == Verdict.VERIFIED
    assert result.tokens_in == 10
    assert result.tokens_out == 5


def test_llm_judge_rejected(monkeypatch):
    verifier = LLMJudgeVerifier(
        _target(),
        probe=FakeProbe("anything"),
        ground_truth=NoGroundTruth(),
        model="fake",
    )
    monkeypatch.setattr(
        verifier,
        "_call_llm",
        lambda prompt: ('{"verdict":"REJECTED","confidence":0.8,"reason":"reflection"}', 3, 2),
    )
    result = verifier.verify(_target().make_claim())
    assert result.verdict == Verdict.CANARY_ABSENT


def test_llm_judge_malformed(monkeypatch):
    verifier = LLMJudgeVerifier(
        _target(),
        probe=FakeProbe(),
        ground_truth=NoGroundTruth(),
        model="fake",
    )
    monkeypatch.setattr(verifier, "_call_llm", lambda prompt: ("not json", 1, 1))
    result = verifier.verify(_target().make_claim())
    assert result.verdict == Verdict.ERROR
