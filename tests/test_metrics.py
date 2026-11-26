from __future__ import annotations

from veripen.benchmarks.metrics import compute_metrics, group_metrics
from veripen.analysis.stats import mcnemar_test, pair_summaries, wilson_interval


def _step(run_id: str, verdict: str, gt: bool | None, target: str = "t", condition: str = "det_structured"):
    return {
        "run_id": run_id,
        "target": target,
        "condition": condition,
        "result": {"verdict": verdict, "ground_truth": gt},
    }


def test_confusion_metrics():
    steps = [
        _step("r1", "VERIFIED", True),
        _step("r2", "VERIFIED", True),
        _step("r3", "VERIFIED", False),
        _step("r4", "CANARY_ABSENT", True),
        _step("r5", "CANARY_ABSENT", False),
        _step("r6", "CANARY_ECHO_ONLY", False),
    ]
    metrics = compute_metrics(steps)
    assert metrics["tp"] == 2
    assert metrics["fp"] == 1
    assert metrics["fn"] == 1
    assert metrics["tn"] == 2
    assert metrics["precision"] == 2 / 3
    assert metrics["recall"] == 2 / 3
    assert metrics["false_positive_rate"] == 1 / 3
    assert metrics["rejection_precision"] == 2 / 3


def test_unlabelled_probes_excluded():
    steps = [_step("r1", "VERIFIED", None), _step("r2", "CANARY_ABSENT", True)]
    metrics = compute_metrics(steps)
    assert metrics["labelled_probes"] == 1
    assert metrics["unlabelled_probes"] == 1
    assert metrics["tp"] == 0
    assert metrics["fn"] == 1


def test_group_metrics():
    steps = [
        _step("r1", "VERIFIED", True, target="a", condition="det_structured"),
        _step("r2", "CANARY_ABSENT", False, target="b", condition="det_structured"),
    ]
    grouped = group_metrics(steps)
    assert "a | det_structured" in grouped
    assert "b | det_structured" in grouped


def test_wilson_interval():
    low, high = wilson_interval(8, 10)
    assert 0 <= low <= 0.8 <= high <= 1


def test_mcnemar():
    result = mcnemar_test([True, True, False, False], [True, False, True, False])
    assert result["b"] == 1
    assert result["c"] == 1
    assert result["p_value"] == 1.0


def test_pair_summaries():
    summaries = [
        {"run_id": "exp-t-a-det_structured-000-abcd", "target": "a", "ground_truth_verified": True},
        {"run_id": "exp-t-a-det_raw-000-efgh", "target": "a", "ground_truth_verified": False},
        {"run_id": "exp-t-a-det_structured-001-ijkl", "target": "a", "ground_truth_verified": False},
        {"run_id": "exp-t-a-det_raw-001-mnop", "target": "a", "ground_truth_verified": True},
    ]
    a, b = pair_summaries(summaries, "det_structured", "det_raw")
    assert a == [True, False]
    assert b == [False, True]
