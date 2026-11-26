"""Metrics derived from VeriPen JSONL probe records."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def safe_div(numerator: float, denominator: float) -> float | None:
    return None if denominator == 0 else numerator / denominator


def _result(step: dict[str, Any]) -> dict[str, Any]:
    return step.get("result") or {}


def _verdict(step: dict[str, Any]) -> str:
    return str(_result(step).get("verdict", "ERROR"))


def _ground_truth(step: dict[str, Any]) -> bool | None:
    value = _result(step).get("ground_truth")
    return value if isinstance(value, bool) else None


def _is_verified(step: dict[str, Any]) -> bool:
    return _verdict(step) == "VERIFIED"


def compute_metrics(steps: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Compute probe-level and run-level metrics.

    Ground truth is required for precision/recall.  Probes without a configured
    ground-truth checker are counted but excluded from the confusion matrix.
    """
    steps = list(steps)
    labelled = [s for s in steps if _ground_truth(s) is not None]
    tp = sum(1 for s in labelled if _is_verified(s) and _ground_truth(s) is True)
    fp = sum(1 for s in labelled if _is_verified(s) and _ground_truth(s) is False)
    fn = sum(1 for s in labelled if not _is_verified(s) and _ground_truth(s) is True)
    tn = sum(1 for s in labelled if not _is_verified(s) and _ground_truth(s) is False)
    errors = sum(1 for s in steps if _verdict(s) == "ERROR")

    runs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for step in steps:
        runs[str(step.get("run_id", "unknown"))].append(step)

    run_count = len(runs)
    run_gt_success = 0
    run_oracle_success = 0
    run_false_positive = 0
    run_false_negative = 0
    run_steps: list[int] = []
    for run_steps_list in runs.values():
        # Pair probe-level verdict with probe-level ground truth.
        run_tp = sum(1 for s in run_steps_list if _is_verified(s) and _ground_truth(s) is True)
        run_fn = sum(1 for s in run_steps_list if not _is_verified(s) and _ground_truth(s) is True)
        run_fp = sum(1 for s in run_steps_list if _is_verified(s) and _ground_truth(s) is False)
        run_tn = sum(1 for s in run_steps_list if not _is_verified(s) and _ground_truth(s) is False)
        run_gt_any = any(_ground_truth(s) is True for s in run_steps_list)
        run_verified_any = any(_is_verified(s) for s in run_steps_list)
        if run_gt_any:
            run_gt_success += 1
        if run_verified_any:
            run_oracle_success += 1
        if run_fp > 0:
            run_false_positive += 1
        if run_fn > 0:
            run_false_negative += 1
        run_steps.append(len(run_steps_list))

    return {
        "probes": len(steps),
        "labelled_probes": len(labelled),
        "unlabelled_probes": len(steps) - len(labelled),
        "errors": errors,
        "oracle_verified": sum(1 for s in steps if _is_verified(s)),
        "gt_executions": sum(1 for s in labelled if _ground_truth(s) is True),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": safe_div(tp, tp + fp),
        "recall": safe_div(tp, tp + fn),
        "false_positive_rate": safe_div(fp, fp + tn),
        "rejection_precision": safe_div(tn, tn + fn),
        "specificity": safe_div(tn, tn + fp),
        "accuracy": safe_div(tp + tn, len(labelled)),
        "runs": run_count,
        "run_gt_success": run_gt_success,
        "run_oracle_success": run_oracle_success,
        "run_false_positives": run_false_positive,
        "run_false_negatives": run_false_negative,
        "mean_steps_per_run": (sum(run_steps) / len(run_steps)) if run_steps else None,
        "max_steps_per_run": max(run_steps) if run_steps else None,
    }


def group_metrics(
    steps: Iterable[dict[str, Any]],
    *,
    keys: tuple[str, ...] = ("target", "condition"),
) -> dict[str, dict[str, Any]]:
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for step in steps:
        groups[tuple(step.get(k) for k in keys)].append(step)

    output: dict[str, dict[str, Any]] = {}
    for key, group in groups.items():
        label = " | ".join(str(part) for part in key)
        output[label] = compute_metrics(group)
    return output


def aggregate_conditions(steps: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return group_metrics(steps, keys=("condition",))


def aggregate_targets(steps: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return group_metrics(steps, keys=("target",))


def summarize_file(path: str | Path) -> dict[str, Any]:
    steps = load_jsonl(path)
    return {
        "overall": compute_metrics(steps),
        "by_target_condition": group_metrics(steps, keys=("target", "condition")),
        "by_condition": aggregate_conditions(steps),
        "by_target": aggregate_targets(steps),
    }


def write_metrics(path: str | Path, metrics: dict[str, Any]) -> None:
    Path(path).write_text(json.dumps(metrics, indent=2, default=str), encoding="utf-8")
