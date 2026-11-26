"""Plot helpers (optional analysis extra)."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _plt():  # pragma: no cover - optional dependency
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def plot_condition_metrics(metrics: dict[str, dict[str, Any]], path: str | Path) -> str | None:
    """Bar chart of precision, recall, and false-positive rate by condition."""
    if not metrics:
        return None
    plt = _plt()
    conditions = sorted(metrics)
    series = {
        "precision": [metrics[c].get("precision") or 0.0 for c in conditions],
        "recall": [metrics[c].get("recall") or 0.0 for c in conditions],
        "false positive rate": [metrics[c].get("false_positive_rate") or 0.0 for c in conditions],
    }
    x = range(len(conditions))
    width = 0.25
    fig, ax = plt.subplots(figsize=(max(6, len(conditions) * 1.8), 4.5))
    for offset, (label, values) in enumerate(series.items()):
        positions = [i + (offset - 1) * width for i in x]
        ax.bar(positions, values, width=width, label=label)
    ax.set_xticks(list(x))
    ax.set_xticklabels(conditions, rotation=15, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("rate")
    ax.set_title("VeriPen ablation metrics")
    ax.legend()
    fig.tight_layout()
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160)
    plt.close(fig)
    return str(output)


def plot_steps_distribution(steps: list[dict[str, Any]], path: str | Path) -> str | None:
    """Box plot of probes per run, grouped by condition."""
    if not steps:
        return None
    plt = _plt()
    grouped: dict[str, list[int]] = {}
    run_counts: dict[tuple[str, str], int] = {}
    condition_by_run: dict[str, str] = {}
    for step in steps:
        run_id = str(step.get("run_id", ""))
        condition = str(step.get("condition", "unknown"))
        condition_by_run[run_id] = condition
        key = (run_id, condition)
        run_counts[key] = run_counts.get(key, 0) + 1
    for (run_id, condition), count in run_counts.items():
        grouped.setdefault(condition, []).append(count)
    if not grouped:
        return None
    labels = sorted(grouped)
    data = [grouped[label] for label in labels]
    fig, ax = plt.subplots(figsize=(max(5, len(labels) * 1.6), 4))
    try:
        ax.boxplot(data, tick_labels=labels)
    except TypeError:  # matplotlib < 3.9
        ax.boxplot(data, labels=labels)
    ax.set_ylabel("probes per run")
    ax.set_title("Probe budget by condition")
    fig.tight_layout()
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160)
    plt.close(fig)
    return str(output)
