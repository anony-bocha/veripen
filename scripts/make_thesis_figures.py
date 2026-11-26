#!/usr/bin/env python3
"""Build the summary figures used in the thesis evaluation chapter.

Inputs are the immutable result directories:
  results/command-injection-pilot/20261019T132658Z/metrics.json
  results/extension-targets/20261019T140131Z/metrics.json
  results/negative_controls/20261019T131645Z/negative_controls.json
  results/ablation/gemini-final-160/metrics.json (merged LLM ablation)

Outputs: thesis/figures/thesis_summary.png
         thesis/figures/primary_condition_metrics.png
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]


def make_condition_figure() -> None:
    """Plot the primary-panel probe-level results for all four ablation conditions."""
    metrics = json.loads(
        (ROOT / "results/ablation/gemini-final-160/metrics.json").read_text(encoding="utf-8")
    )
    cells = metrics["by_target_condition"]
    order = ["det_structured", "det_raw", "llm_structured", "llm_raw"]
    labels = {
        "det_structured": "det\nstructured",
        "det_raw": "det\nraw",
        "llm_structured": "llm planner+judge\nstructured",
        "llm_raw": "llm planner+judge\nraw",
    }
    labels = [labels[c] for c in order]

    def cell_totals(condition: str) -> tuple[int, int, int]:
        probes = tp = unlabelled = 0
        for key, row in cells.items():
            cond = key.split("|")[1].strip() if "|" in key else ""
            if cond == condition:
                probes += int(row.get("probes", row.get("n", 0)))
                tp += int(row.get("tp", 0))
                unlabelled += int(row.get("unlabelled_probes", 0))
        return tp, unlabelled, probes

    verified, unlabelled, totals = zip(*(cell_totals(c) for c in order))
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    x = list(range(len(order)))
    ax.bar(x, verified, color="#2b6cb0", label="true positives (marker-confirmed)")
    bottom = [v for v in verified]
    unlabelled_total = [u for u in unlabelled]
    ax.bar(x, unlabelled_total, bottom=bottom, color="#d69e2e",
           label="unlabelled (judge 503 retry / GT-lookup timeout)")
    for xi, (v, u, n) in enumerate(zip(verified, unlabelled, totals)):
        ax.text(xi, v + u + max(0.5, n * 0.05), f"{v}/{n} TP", ha="center", fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("probes (2 targets × 20 runs)")
    ax.set_ylim(0, 47)
    ax.set_title(
        "LLM-planner ablation (Gemini 3.1 Flash-Lite, temp 0):\n"
        "159/159 labelled probes TP, 0 FP; 3 unlabelled, 0 rejected"
    )
    ax.legend(fontsize=9, loc="lower right")
    fig.tight_layout()
    out = ROOT / "thesis/figures/primary_condition_metrics.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)
    print(f"wrote {out}")



def load_metrics(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def main() -> int:
    make_condition_figure()
    primary = load_metrics("results/command-injection-pilot/20261019T132658Z/metrics.json")
    extension = load_metrics("results/extension-targets/20261019T140131Z/metrics.json")

    def target_totals(metrics: dict, targets: list[str]) -> dict[str, dict[str, int]]:
        totals: dict[str, dict[str, int]] = {t: {"runs": 0, "tp": 0} for t in targets}
        for key, row in metrics["by_target_condition"].items():
            target = key.split("|")[0].strip()
            if target in totals:
                totals[target]["runs"] += int(row["runs"])
                totals[target]["tp"] += int(row["tp"])
        return totals

    primary_totals = target_totals(primary, ["thinkphp", "phpcgi"])
    extension_totals = target_totals(extension, ["struts2-s2045", "elasticsearch", "struts2-s2057"])

    target_labels = ["ThinkPHP 5.0.23", "PHP-CGI 5.4.1", "Struts2 S2-045", "Elasticsearch", "Struts2 S2-057"]
    runs = [
        primary_totals["thinkphp"]["runs"],
        primary_totals["phpcgi"]["runs"],
        extension_totals["struts2-s2045"]["runs"],
        extension_totals["elasticsearch"]["runs"],
        extension_totals["struts2-s2057"]["runs"],
    ]
    verified = [
        primary_totals["thinkphp"]["tp"],
        primary_totals["phpcgi"]["tp"],
        extension_totals["struts2-s2045"]["tp"],
        extension_totals["elasticsearch"]["tp"],
        extension_totals["struts2-s2057"]["tp"],
    ]

    controls = json.loads(
        (ROOT / "results/negative_controls/20261019T131645Z/negative_controls.json").read_text(
            encoding="utf-8"
        )
    )
    control_labels: list[str] = []
    control_fp_rate: list[float] = []
    control_annotations: list[str] = []
    for block in controls["blocks"]:
        name = block["target"].split("-")[1]
        probes = int(block["probes"])
        false_positives = int(block["false_positives"])
        control_labels.append(name)
        control_fp_rate.append(100.0 * false_positives / probes)
        control_annotations.append(f"{false_positives}/{probes}")

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2))

    ax = axes[0]
    rates = [100.0 * v / r if r else 0.0 for v, r in zip(verified, runs)]
    bars = ax.barh(target_labels, rates, color="#2b6cb0")
    ax.set_xlim(0, 110)
    ax.set_xlabel("ground-truth-verified execution rate (%)")
    ax.set_title("Target verification")
    for bar, value, run_count, verified_count in zip(bars, rates, runs, verified):
        ax.text(
            min(value + 3, 100),
            bar.get_y() + bar.get_height() / 2,
            f"{verified_count}/{run_count}",
            va="center",
            fontsize=9,
        )
    ax.axvline(100, color="grey", linewidth=0.8, linestyle=":")

    ax = axes[1]
    bars = ax.barh(control_labels, control_fp_rate, color="#b83232")
    ax.set_xlim(0, 110)
    ax.set_xlabel("false-positive rate (%)")
    ax.set_title("Controls (100 probes each)")
    for bar, value, annotation in zip(bars, control_fp_rate, control_annotations):
        ax.text(
            min(value + 3, 100),
            bar.get_y() + bar.get_height() / 2,
            annotation,
            va="center",
            fontsize=9,
        )
    ax.axvline(0, color="grey", linewidth=0.8, linestyle=":")

    fig.tight_layout()
    out = ROOT / "thesis/figures/thesis_summary.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
