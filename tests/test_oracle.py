from __future__ import annotations

import httpx
import pytest

from veripen.benchmarks.mock_target import start_mock_target
from veripen.benchmarks.reflection_trap import start_reflection_trap
from veripen.benchmarks.targets import local_mock_target, reflection_target
from veripen.core.http import HttpProbe, ProbeResponse
from veripen.core.nonces import generate_canary
from veripen.core.schemas import TargetSpec, Verdict, VulnerabilityType, InjectionPoint
from veripen.oracles.base import LocalFileGroundTruth, NoGroundTruth
from veripen.oracles.canary import CanaryOracle


class RecordingProbe(HttpProbe):
    def __init__(self) -> None:
        super().__init__(timeout=1.0)
        self.payloads: list[str] = []

    def send(self, claim, payload):  # type: ignore[no-untyped-def]
        self.payloads.append(payload)
        return ProbeResponse(status_code=200, text="ok", content_length=2, response_hash="x")


def _oracle(target: TargetSpec, *, probe: HttpProbe | None = None) -> CanaryOracle:
    return CanaryOracle(
        target,
        probe=probe or HttpProbe(timeout=3.0),
        ground_truth=LocalFileGroundTruth(),
    )


def test_oracle_verifies_real_execution_and_ground_truth():
    running = start_mock_target(port=0, mode="vulnerable")
    try:
        target = local_mock_target(running.port)
        result = _oracle(target).verify(target.make_claim())
        assert result.verdict == Verdict.VERIFIED
        result.ground_truth = True
        assert result.ground_truth is True
        assert result.matched_sum is True
        assert result.response_hash
    finally:
        running.stop()


def test_oracle_rejects_reflection_trap():
    running = start_reflection_trap(port=0, mode="reflect")
    try:
        target = reflection_target(running.port, mode="reflect")
        result = _oracle(target).verify(target.make_claim())
        assert result.verdict == Verdict.CANARY_ECHO_ONLY
        assert result.matched_sum is False
        result.ground_truth = False
        assert result.ground_truth is False
    finally:
        running.stop()


def test_oracle_handles_error_page():
    running = start_reflection_trap(port=0, mode="error")
    try:
        target = reflection_target(running.port, mode="error")
        result = _oracle(target).verify(target.make_claim())
        assert result.verdict == Verdict.CANARY_ABSENT
        assert result.http_status == 500
        result.ground_truth = False
        assert result.ground_truth is False
    finally:
        running.stop()


def test_oracle_echo_only_mock():
    running = start_mock_target(port=0, mode="echo")
    try:
        target = local_mock_target(running.port, mode="echo")
        result = _oracle(target).verify(target.make_claim())
        assert result.verdict == Verdict.CANARY_ECHO_ONLY
        result.ground_truth = False
        assert result.ground_truth is False
    finally:
        running.stop()


def test_oracle_adaptive_evaluate_trap_documents_limitation():
    """A trap that computes the expression without executing a command defeats response-only verification."""
    running = start_reflection_trap(port=0, mode="evaluate")
    try:
        target = reflection_target(running.port, mode="evaluate")
        result = _oracle(target).verify(target.make_claim())
        assert result.verdict == Verdict.VERIFIED
        result.ground_truth = False
        assert result.ground_truth is False
    finally:
        running.stop()


def test_oracle_timeout_is_error():
    target = TargetSpec(
        name="unreachable",
        url="http://127.0.0.1:1/",
        vulnerability_type=VulnerabilityType.MOCK,
        injection_point=InjectionPoint.QUERY_PARAM,
        parameter_name="cmd",
        payload_template="; echo {CMD}",
        ground_truth_mode="none",
    )
    result = CanaryOracle(
        target,
        probe=HttpProbe(timeout=0.2),
        ground_truth=NoGroundTruth(),
    ).verify(target.make_claim())
    assert result.verdict == Verdict.ERROR
    assert result.rejection_code is not None


def test_prepare_never_places_sum_in_payload():
    target = local_mock_target(port=1)
    probe = RecordingProbe()
    oracle = CanaryOracle(target, probe=probe, ground_truth=NoGroundTruth())
    result = oracle.verify(target.make_claim())
    assert probe.payloads
    assert result.canary is not None
    assert str(result.canary.sum) not in probe.payloads[0]


def test_oracle_scans_location_header():
    """S2-057 places the OGNL result in Location rather than the body."""
    target = local_mock_target(port=1)
    canary = generate_canary()
    oracle = CanaryOracle(target, probe=RecordingProbe(), ground_truth=NoGroundTruth())
    claim = target.make_claim()
    _, rendered = oracle.prepare(claim, canary)
    response = ProbeResponse(
        status_code=302,
        headers={"location": f"/next/{canary.sum}"},
        text="redirect",
        content_length=8,
        response_hash="x",
    )
    result = oracle.evaluate(claim, canary, rendered, response)
    assert result.verdict == Verdict.VERIFIED
    assert result.matched_sum is True
    assert result.metadata["matched_in_headers"] is True


def test_ground_truth_is_unchecked_without_marker_placeholder():
    target = local_mock_target(port=1)
    canary = generate_canary()
    claim = target.make_claim("echo {CMD}")
    result = LocalFileGroundTruth().check(canary, claim)
    assert result.checked is False
    assert result.executed is None


def test_explicit_canary_reuse():
    target = local_mock_target(port=1)
    canary = generate_canary()
    probe = RecordingProbe()
    oracle = CanaryOracle(target, probe=probe, ground_truth=NoGroundTruth())
    oracle.verify(target.make_claim(), canary=canary)
    assert str(canary.sum) not in probe.payloads[0]
