#!/usr/bin/env python3
"""Print a compact table from a VeriPen results directory."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("results", help="experiment directory")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    root = Path(args.results)
    summaries = load_jsonl(root / "summaries.jsonl")
    steps = load_jsonl(root / "steps.jsonl")
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in summaries:
        groups[(row.get("target", "?"), row.get("condition", "?"))].append(row)

    output = []
    for (target, condition), rows in sorted(groups.items()):
        probes = [s for s in steps if s.get("target") == target and s.get("condition") == condition]
        durations = [float(r.get("duration_s", 0.0)) for r in rows]
        output.append(
            {
                "target": target,
                "condition": condition,
                "runs": len(rows),
                "probes": len(probes),
                "verified": sum(1 for r in rows if r.get("verified")),
                "gt_verified": sum(1 for r in rows if r.get("ground_truth_verified")),
                "false_positive_runs": sum(1 for r in rows if r.get("oracle_false_positives")),
                "mean_steps": round(statistics.mean(float(r.get("steps", 0)) for r in rows), 3),
                "mean_duration_s": round(statistics.mean(durations), 3),
                "median_duration_s": round(statistics.median(durations), 3),
                "tokens_in": sum(int(r.get("tokens_in", 0)) for r in rows),
                "tokens_out": sum(int(r.get("tokens_out", 0)) for r in rows),
                "errors": sum(1 for r in rows if r.get("error")),
            }
        )

    if args.json:
        print(json.dumps(output, indent=2))
        return 0

    headers = [
        "target",
        "condition",
        "runs",
        "probes",
        "verified",
        "gt_verified",
        "mean_steps",
        "mean_duration_s",
        "tokens_in",
        "tokens_out",
    ]
    widths = {h: max(len(h), max(len(str(row[h])) for row in output)) for h in headers}
    print("  ".join(h.ljust(widths[h]) for h in headers))
    print("  ".join("-" * widths[h] for h in headers))
    for row in output:
        print("  ".join(str(row[h]).ljust(widths[h]) for h in headers))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
