#!/usr/bin/env python3
"""Local negative-control stress test.

Runs N probes against the mock vulnerable target and each reflection trap mode.
No Docker or LLM key is required.  The output is a JSON record suitable for the
thesis's negative-control table.

Usage:
    python scripts/negative_controls.py --probes 100 --out results/negative_controls
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from veripen.benchmarks.mock_target import start_mock_target
from veripen.benchmarks.reflection_trap import start_reflection_trap
from veripen.benchmarks.targets import local_mock_target, reflection_target
from veripen.core.http import HttpProbe
from veripen.core.schemas import TargetSpec, Verdict
from veripen.oracles.base import LocalFileGroundTruth, NoGroundTruth
from veripen.oracles.canary import CanaryOracle


def run_block(target: TargetSpec, probes: int, *, ground_truth: bool) -> dict:
    oracle = CanaryOracle(
        target,
        probe=HttpProbe(timeout=5.0),
        ground_truth=LocalFileGroundTruth() if ground_truth else NoGroundTruth(),
    )
    counts: Counter[str] = Counter()
    gt_counts: Counter[str] = Counter()
    markers: list[Path] = []
    false_positives = 0
    verified_and_executed = 0
    for _ in range(probes):
        result = oracle.verify(target.make_claim())
        counts[result.verdict.value] += 1
        if result.ground_truth is True:
            gt_counts["executed"] += 1
        elif result.ground_truth is False:
            gt_counts["not_executed"] += 1
        else:
            gt_counts["unchecked"] += 1
        if result.verdict == Verdict.VERIFIED and result.ground_truth is False:
            false_positives += 1
        if result.verdict == Verdict.VERIFIED and result.ground_truth is True:
            verified_and_executed += 1
        if result.canary:
            markers.append(Path(result.canary.ground_truth_path))
    for marker in markers:
        try:
            marker.unlink(missing_ok=True)
        except OSError:
            pass
    return {
        "target": target.name,
        "probes": probes,
        "verdicts": dict(counts),
        "ground_truth": dict(gt_counts),
        "false_positives": false_positives,
        "verified_and_executed": verified_and_executed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probes", type=int, default=100)
    parser.add_argument("--out", default="results/negative_controls")
    args = parser.parse_args()

    mock = start_mock_target(port=0, mode="vulnerable")
    traps = {
        mode: start_reflection_trap(port=0, mode=mode)
        for mode in ("reflect", "truncate", "error", "evaluate")
    }
    try:
        blocks = [
            run_block(local_mock_target(mock.port), args.probes, ground_truth=True)
        ]
        for mode, server in traps.items():
            blocks.append(
                run_block(reflection_target(server.port, mode=mode), args.probes, ground_truth=True)
            )
    finally:
        mock.stop()
        for server in traps.values():
            server.stop()

    # The evaluate trap deliberately produces VERIFIED with ground_truth=False;
    # report it as an adaptive limitation rather than as a soundness failure of a
    # non-adaptive target.
    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "probes_per_block": args.probes,
        "blocks": blocks,
    }
    output_dir = Path(args.out) / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "negative_controls.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    print(f"\nwritten to {output_dir / 'negative_controls.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
