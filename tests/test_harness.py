from __future__ import annotations

from pathlib import Path

from veripen.benchmarks.harness import ExperimentRunner
from veripen.benchmarks.metrics import load_jsonl
from veripen.benchmarks.mock_target import start_mock_target
from veripen.benchmarks.reflection_trap import start_reflection_trap
from veripen.benchmarks.targets import local_mock_target, reflection_target
from veripen.core.config import Settings
from veripen.core.schemas import ExperimentConfig


def _run(tmp_path: Path, target, *, condition: str = "det_structured", max_steps: int = 3):
    config = ExperimentConfig(
        name="test",
        targets=[],
        conditions=[condition],
        runs_per_condition=1,
        max_steps=max_steps,
        planner="heuristic",
        output_dir=str(tmp_path),
        store_responses=True,
        log_canaries=True,
    )
    runner = ExperimentRunner(settings=Settings(results_dir=tmp_path))
    outputs = runner.run(config, targets=[target], start_targets=False)
    summaries = load_jsonl(outputs.summaries_path)
    steps = load_jsonl(outputs.steps_path)
    return outputs, summaries, steps


def test_harness_verifies_mock_target(tmp_path):
    running = start_mock_target(port=0, mode="vulnerable")
    try:
        target = local_mock_target(running.port)
        _, summaries, steps = _run(tmp_path, target)
        assert len(summaries) == 1
        assert summaries[0]["verified"] is True
        assert summaries[0]["ground_truth_verified"] is True
        assert summaries[0]["steps"] == 1
        assert steps[0]["result"]["verdict"] == "VERIFIED"
        assert steps[0]["result"]["ground_truth"] is True
    finally:
        running.stop()


def test_harness_rejects_reflection_trap(tmp_path):
    running = start_reflection_trap(port=0, mode="reflect")
    try:
        target = reflection_target(running.port)
        _, summaries, steps = _run(tmp_path, target, max_steps=2)
        assert summaries[0]["verified"] is False
        assert summaries[0]["ground_truth_verified"] is False
        assert summaries[0]["oracle_false_positives"] == 0
        assert len(steps) == 2
        assert all(step["result"]["verdict"] == "CANARY_ECHO_ONLY" for step in steps)
    finally:
        running.stop()


def test_harness_raw_feedback_mode(tmp_path):
    running = start_mock_target(port=0, mode="vulnerable")
    try:
        target = local_mock_target(running.port)
        _, summaries, steps = _run(tmp_path, target, condition="det_raw")
        assert summaries[0]["verified"] is True
        assert steps[0]["feedback"]["status"] == "VERIFIED"
    finally:
        running.stop()


def test_harness_does_not_leak_ground_truth_to_feedback(tmp_path):
    running = start_mock_target(port=0, mode="vulnerable")
    try:
        target = local_mock_target(running.port)
        _, _, steps = _run(tmp_path, target)
        assert "ground_truth" not in steps[0]["feedback"]["metadata"]
    finally:
        running.stop()
