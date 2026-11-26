#!/usr/bin/env python3
"""Degenerative-loop analysis over recorded run traces.

The proposal defines a loop metric and Proposition 3 predicts that feedback
reduces re-examinations of dead branches (Section 3.2).  This script measures
the observable part of that claim from the JSONL traces: how many probes a run
used, and how often a run repeated a payload it had already sent.

It does not model feedback steering.  The heuristic planner used in the
deterministic cells advances a scripted variant list, so a zero repeat count is
a property of that planner, not evidence that structured feedback steers an LLM.

Usage:
    python scripts/loop_analysis.py \
        --steps results/command-injection-pilot/20261019T132658Z/steps.jsonl \
        --steps results/extension-targets/20261019T140131Z/steps.jsonl
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path


def analyse(path: Path) -> dict:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_run: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_run[row["run_id"]].append(row)

    repeated_by_run = 0
    repeated_payloads = 0
    for steps in by_run.values():
        payloads = [step["claim"]["candidate_payload"] for step in steps]
        duplicates = len(payloads) - len(set(payloads))
        repeated_payloads += duplicates
        if duplicates:
            repeated_by_run += 1

    steps_per_run = [len(steps) for steps in by_run.values()]
    by_target: dict[str, dict] = {}
    for target in sorted({row["target"] for row in rows}):
        target_rows = [row for row in rows if row["target"] == target]
        target_runs = {row["run_id"] for row in target_rows}
        target_steps = [
            [row for row in target_rows if row["run_id"] == run_id]
            for run_id in target_runs
        ]
        target_repeats = 0
        for steps in target_steps:
            payloads = [step["claim"]["candidate_payload"] for step in steps]
            target_repeats += len(payloads) - len(set(payloads))
        by_target[target] = {
            "runs": len(target_runs),
            "probes": len(target_rows),
            "mean_steps_per_run": (
                sum(len(steps) for steps in target_steps) / len(target_steps)
                if target_steps
                else None
            ),
            "max_steps_per_run": max((len(steps) for steps in target_steps), default=0),
            "repeated_payloads": target_repeats,
            "verdicts": dict(Counter(row["result"]["verdict"] for row in target_rows)),
            "rejection_codes": dict(
                Counter(
                    row["result"]["rejection_code"]
                    for row in target_rows
                    if row["result"].get("rejection_code")
                )
            ),
        }

    return {
        "steps_file": str(path),
        "runs": len(by_run),
        "probes": len(rows),
        "mean_steps_per_run": sum(steps_per_run) / len(steps_per_run) if steps_per_run else None,
        "max_steps_per_run": max(steps_per_run, default=0),
        "runs_with_repeated_payload": repeated_by_run,
        "repeated_payloads": repeated_payloads,
        "verdicts": dict(Counter(row["result"]["verdict"] for row in rows)),
        "rejection_codes": dict(
            Counter(
                row["result"]["rejection_code"]
                for row in rows
                if row["result"].get("rejection_code")
            )
        ),
        "by_target": by_target,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", action="append", required=True)
    parser.add_argument("--out", default="results/loop-analysis")
    args = parser.parse_args()

    summary = {
        "timestamp": datetime.now(UTC).isoformat(),
        "note": (
            "Measured from recorded traces. The heuristic planner advances a "
            "scripted variant list and ignores feedback content, so the repeat "
            "count measures the absence of repetition, not feedback steering."
        ),
        "experiments": [analyse(Path(path)) for path in args.steps],
    }
    output_dir = Path(args.out) / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "loop_analysis.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    print(f"\nwritten to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
