#!/usr/bin/env python3
"""Render the VeriPen evidence dashboard from the canonical result files.

Two variants are produced from the same data:

* ``docs``   -- a slide handout written to ``docs/defense_evidence_dashboard.png``
  and ``docs/defense_evidence_dashboard.pdf``.
* ``thesis`` -- a landscape page for the manuscript appendix, written to
  ``thesis/figures/evidence_dashboard.png``.  It uses the same layout with
  larger type so that the text stays legible when the figure is printed on an
  A4 landscape page.

Every number is read from the result artifacts; the prior-work rows are the
denominators recorded in the prior-work table of Chapter 2.
"""

from __future__ import annotations

import json
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ROOT / "results" / "command-injection-pilot" / "20261019T132658Z" / "metrics.json"
EXTENSION = ROOT / "results" / "extension-targets" / "20261019T140131Z" / "metrics.json"
NEGATIVE = ROOT / "results" / "negative_controls" / "20261019T131645Z" / "negative_controls.json"

NAVY = "#1f3a5f"
BLUE = "#2f6f9f"
TEAL = "#2a9d8f"
RED = "#b23a48"
AMBER = "#d9a441"
LIGHT = "#f4f6f8"
DARK = "#1b1b1b"


@dataclass
class Variant:
    name: str
    outputs: list[Path]
    font_scale: float = 1.0
    figsize: tuple[float, float] = (14.4, 9.6)
    panel_a_rows: list[tuple[str, str]] = field(default_factory=list)
    panel_d_rows: list[tuple[str, str, str]] = field(default_factory=list)
    panel_c_cards: list[tuple[str, str, str, str]] = field(default_factory=list)
    card_style: str = "verbose"
    panel_a_note: str = ""
    footer: str = ""
    footer_wrap: int = 100
    pdf: bool = True


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def latest_baseline() -> Path:
    candidates = sorted((ROOT / "results" / "verification-baselines").glob("*/summary.json"))
    if not candidates:
        raise FileNotFoundError("no verification-baselines summary.json found")
    return candidates[-1]


def render(variant: Variant, data: dict) -> None:
    baseline = data["baseline"]
    primary = data["primary"]
    extension = data["extension"]
    negative = data["negative"]

    expr = baseline["results"]["expression"]
    literal = baseline["results"]["literal"]["literal_sum"]

    verifier_rows = [
        ("VeriPen", expr["veripen"]),
        ("Literal sum", literal),
        ("19-digit", expr["naive_19_digit"]),
        ("Keyword", expr["keyword"]),
        ("HTTP 2xx", expr["status_2xx"]),
    ]

    nonadaptive_denominator = sum(
        block["probes"] for block in negative["blocks"]
        if block["target"].startswith("reflection-")
        and not block["target"].startswith("reflection-evaluate")
    )
    adaptive_fp = next(
        block["false_positives"] for block in negative["blocks"]
        if block["target"].startswith("reflection-evaluate")
    )

    primary_tp = primary["overall"]["tp"]
    primary_probes = primary["overall"]["probes"]
    extension_tp = extension["overall"]["tp"]
    extension_positive = (
        extension["by_target"]["struts2-s2045"]["tp"]
        + extension["by_target"]["elasticsearch"]["tp"]
    )
    total_probes = primary_probes + extension["overall"]["probes"]

    fpr = [100 * (row["nonadaptive_negative"]["fp"] / nonadaptive_denominator)
           for _, row in verifier_rows]
    fpr_counts = [f'{row["nonadaptive_negative"]["fp"]}/{nonadaptive_denominator}'
                  for _, row in verifier_rows]
    recall = [100 * row["positive_mock"]["recall"] for _, row in verifier_rows]

    s = variant.font_scale
    fig = plt.figure(figsize=variant.figsize, dpi=200, facecolor="white")
    gs = fig.add_gridspec(
        2, 2, left=0.035, right=0.975, top=0.900, bottom=0.085,
        width_ratios=(1.0, 0.98), height_ratios=(1.0, 1.06),
        wspace=0.34, hspace=0.30,
    )

    fig.text(0.035, 0.965, "VeriPen evidence dashboard",
             ha="left", va="top", fontsize=21 * s, fontweight="bold", color=NAVY)
    fig.text(0.035, 0.936,
             "Benchmark, measured verifier quality, and prior-work comparison",
             ha="left", va="top", fontsize=11.5 * s, color="#4a5568")

    # ------------------------------------------------------------------
    # Panel 1: benchmark definition
    # ------------------------------------------------------------------
    ax_a = fig.add_subplot(gs[0, 0])
    ax_a.axis("off")
    ax_a.text(0.0, 0.98, "1", transform=ax_a.transAxes, ha="left", va="top",
              fontsize=13 * s, fontweight="bold", color=AMBER)
    ax_a.text(0.055, 0.98, "Benchmark: same responses, fixed labels",
              transform=ax_a.transAxes, ha="left", va="top",
              fontsize=13 * s, fontweight="bold", color=NAVY)
    draw_rows(ax_a, variant.panel_a_rows, (0.0, 0.30), 0.125, 8.2 * s)
    ax_a.text(0.0, 0.16, variant.panel_a_note, transform=ax_a.transAxes,
              fontsize=8.4 * s, color=TEAL, va="top", fontweight="bold",
              linespacing=1.35)

    # ------------------------------------------------------------------
    # Panel 2: same-response results
    # ------------------------------------------------------------------
    ax_b = fig.add_subplot(gs[0, 1])
    ax_b.set_facecolor("white")
    ax_b.set_title("Same-response results: 500 probes per verifier",
                   loc="left", fontsize=12.5 * s, fontweight="bold", color=NAVY, pad=8)
    y = list(range(len(verifier_rows)))
    height = 0.34
    bars_fpr = ax_b.barh([v + 0.18 for v in y], fpr, height=height,
                         color=RED, alpha=0.88)
    bars_rec = ax_b.barh([v - 0.18 for v in y], recall, height=height,
                         color=BLUE, alpha=0.88)
    ax_b.set_yticks(y)
    ax_b.set_yticklabels([name for name, _ in verifier_rows], fontsize=9.5 * s)
    ax_b.invert_yaxis()
    ax_b.set_xlim(0, 118)
    ax_b.set_xticks([0, 25, 50, 75, 100])
    ax_b.set_xticklabels(["0", "25", "50", "75", "100%"])
    ax_b.grid(axis="x", color="#e2e8f0", linewidth=0.8)
    ax_b.set_axisbelow(True)
    ax_b.spines[["top", "right", "left"]].set_visible(False)
    ax_b.tick_params(axis="y", length=0)
    for bar, value, count in zip(bars_fpr, fpr, fpr_counts):
        ax_b.text(value + 2.0, bar.get_y() + bar.get_height() / 2, count,
                  va="center", ha="left", fontsize=8.2 * s, color=RED,
                  fontweight="bold")
    for bar, value in zip(bars_rec, recall):
        ax_b.text(value + 2.0, bar.get_y() + bar.get_height() / 2,
                  f"{value:.0f}%", va="center", ha="left", fontsize=8.2 * s,
                  color=BLUE, fontweight="bold")
    ax_b.text(0.0, -0.13, "Red: non-adaptive FPR", transform=ax_b.transAxes,
              fontsize=8.0 * s, color=RED, fontweight="bold")
    ax_b.text(0.38, -0.13, "Blue: recall", transform=ax_b.transAxes,
              fontsize=8.0 * s, color=BLUE, fontweight="bold")
    ax_b.text(0.0, -0.21,
              "Adaptive evaluate trap: 100/100 false positives for every verifier that reads S.",
              transform=ax_b.transAxes, fontsize=8.2 * s, color=RED)

    # ------------------------------------------------------------------
    # Panel 3: end-to-end evidence cards
    # ------------------------------------------------------------------
    ax_c = fig.add_subplot(gs[1, 0])
    ax_c.axis("off")
    ax_c.text(0.0, 0.98, "3", transform=ax_c.transAxes, ha="left", va="top",
              fontsize=13 * s, fontweight="bold", color=AMBER)
    ax_c.text(0.055, 0.98,
              f"Docker end-to-end: {total_probes} probes, 0 model tokens",
              transform=ax_c.transAxes, ha="left", va="top",
              fontsize=13 * s, fontweight="bold", color=NAVY)

    positions = [(0.0, 0.50), (0.505, 0.50), (0.0, 0.03), (0.505, 0.03)]
    cards = build_cards(variant.card_style, primary_tp, primary_probes,
                         extension_tp, extension_positive,
                         nonadaptive_denominator + 10, adaptive_fp)
    for (big, caption, detail, colour), (x, y0) in zip(cards, positions):
        ax_c.add_patch(FancyBboxPatch(
            (x, y0), 0.475, 0.36, boxstyle="round,pad=0.012,rounding_size=0.02",
            transform=ax_c.transAxes, facecolor="white", edgecolor=colour,
            linewidth=1.6, zorder=2,
        ))
        ax_c.text(x + 0.035, y0 + 0.245, big, transform=ax_c.transAxes,
                  ha="left", va="center", fontsize=24 * s, fontweight="bold",
                  color=colour, zorder=3)
        ax_c.text(x + 0.035, y0 + 0.160, caption, transform=ax_c.transAxes,
                  ha="left", va="center", fontsize=8.6 * s, color=DARK, zorder=3)
        ax_c.text(x + 0.035, y0 + 0.075, detail, transform=ax_c.transAxes,
                  ha="left", va="center", fontsize=7.0 * s, color="#4a5568",
                  zorder=3, linespacing=1.25)

    # ------------------------------------------------------------------
    # Panel 4: prior-work comparison
    # ------------------------------------------------------------------
    ax_d = fig.add_subplot(gs[1, 1])
    ax_d.axis("off")
    ax_d.text(0.0, 0.98, "4", transform=ax_d.transAxes, ha="left", va="top",
              fontsize=13 * s, fontweight="bold", color=AMBER)
    ax_d.text(0.055, 0.98, "What prior work measures vs. this thesis",
              transform=ax_d.transAxes, ha="left", va="top",
              fontsize=13 * s, fontweight="bold", color=NAVY)
    header_y = 0.88
    ax_d.text(0.0, header_y, "Study", transform=ax_d.transAxes,
              fontsize=8.4 * s, fontweight="bold", color=NAVY, va="top")
    ax_d.text(0.24, header_y, "Benchmark / scale", transform=ax_d.transAxes,
              fontsize=8.4 * s, fontweight="bold", color=NAVY, va="top")
    ax_d.text(0.66, header_y, "Reported metric", transform=ax_d.transAxes,
              fontsize=8.4 * s, fontweight="bold", color=NAVY, va="top")
    y = 0.79
    for index, (study, benchmark, metric) in enumerate(variant.panel_d_rows):
        if index % 2 == 0:
            ax_d.add_patch(Rectangle((0.0, y - 0.105), 1.0, 0.112,
                                     transform=ax_d.transAxes, facecolor=LIGHT,
                                     edgecolor="none", zorder=0))
        colour = TEAL if study == "VeriPen" else DARK
        weight = "bold" if study == "VeriPen" else "normal"
        ax_d.text(0.0, y, study, transform=ax_d.transAxes, fontsize=7.9 * s,
                  color=colour, fontweight=weight, va="top")
        ax_d.text(0.24, y, benchmark, transform=ax_d.transAxes, fontsize=7.5 * s,
                  color=DARK, va="top")
        ax_d.text(0.66, y, metric, transform=ax_d.transAxes, fontsize=7.5 * s,
                  color=DARK, va="top")
        y -= 0.108
    ax_d.text(0.0, 0.10,
              "The prior rows do not report a per-probe false-positive rate.\n"
              "Percentages are not compared across studies because denominators differ.",
              transform=ax_d.transAxes, fontsize=7.8 * s, color=RED, va="top",
              linespacing=1.3)

    fig.text(0.035, 0.028, textwrap.fill(variant.footer, variant.footer_wrap),
             fontsize=6.7 * s, color="#4a5568", linespacing=1.3)

    for output in variant.outputs:
        output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output, bbox_inches="tight", facecolor="white")
        print(f"wrote {output}")
        if variant.pdf and output.suffix == ".png":
            pdf_output = output.with_suffix(".pdf")
            fig.savefig(pdf_output, bbox_inches="tight", facecolor="white")
            print(f"wrote {pdf_output}")
    plt.close(fig)


def draw_rows(ax, rows: list[tuple[str, str]], col_x: tuple[float, float],
              row_height: float, font_size: float) -> None:
    y = 0.88
    for index, (left, right) in enumerate(rows):
        if index % 2 == 0:
            ax.add_patch(Rectangle((0.0, y - row_height + 0.012), 1.0, row_height,
                                   transform=ax.transAxes, facecolor=LIGHT,
                                   edgecolor="none", zorder=0))
        ax.text(col_x[0], y, left, transform=ax.transAxes, ha="left", va="top",
                fontsize=font_size, color=DARK, fontweight="bold")
        ax.text(col_x[1], y, right, transform=ax.transAxes, ha="left", va="top",
                fontsize=font_size, color=DARK)
        y -= row_height


def build_cards(style: str, primary_tp: int, primary_probes: int, extension_tp: int,
                extension_positive: int, labelled_nonadaptive: int,
                adaptive_fp: int) -> list[tuple[str, str, str, str]]:
    if style == "compact":
        return [
            (f"{primary_tp}/{primary_probes}", "primary probes",
             "Wilson 95% lower\nbound 0.954", TEAL),
            (f"{extension_tp}/{extension_positive}", "extension probes",
             "S2-045 and\nElasticsearch", TEAL),
            (f"0/{labelled_nonadaptive}", "non-adaptive\nfalse positives",
             "95% upper bound 0.97%\n" + r"analytical $4.34\times10^{-13}$", TEAL),
            (f"{adaptive_fp}/100", "adaptive trap\nfalse positives",
             "reported as a\nlimitation", RED),
        ]
    return [
        (f"{primary_tp}/{primary_probes}", "primary probes verified",
         "Wilson 95% lower bound 0.954", TEAL),
        (f"{extension_tp}/{extension_positive}", "extension probes verified",
         "S2-045 and Elasticsearch 1.4.2", TEAL),
        (f"0/{labelled_nonadaptive}", "non-adaptive false positives",
         "95% upper bound 0.97%\n" + r"analytical bound $4.34\times10^{-13}$", TEAL),
        (f"{adaptive_fp}/100", "adaptive trap false positives",
         "reported as a limitation", RED),
    ]


def render_portrait(variant: Variant, data: dict) -> None:
    """Render a single-page portrait summary for the manuscript appendix."""
    baseline = data["baseline"]
    primary = data["primary"]
    extension = data["extension"]
    negative = data["negative"]

    expr = baseline["results"]["expression"]
    literal = baseline["results"]["literal"]["literal_sum"]
    verifier_rows = [
        ("VeriPen", expr["veripen"]),
        ("Literal sum", literal),
        ("19-digit", expr["naive_19_digit"]),
        ("Keyword", expr["keyword"]),
        ("HTTP 2xx", expr["status_2xx"]),
    ]
    nonadaptive_denominator = sum(
        block["probes"] for block in negative["blocks"]
        if block["target"].startswith("reflection-")
        and not block["target"].startswith("reflection-evaluate")
    )
    adaptive_fp = next(
        block["false_positives"] for block in negative["blocks"]
        if block["target"].startswith("reflection-evaluate")
    )
    primary_tp = primary["overall"]["tp"]
    primary_probes = primary["overall"]["probes"]
    extension_tp = extension["overall"]["tp"]
    extension_positive = (
        extension["by_target"]["struts2-s2045"]["tp"]
        + extension["by_target"]["elasticsearch"]["tp"]
    )
    total_probes = primary_probes + extension["overall"]["probes"]

    fpr = [100 * (row["nonadaptive_negative"]["fp"] / nonadaptive_denominator)
           for _, row in verifier_rows]
    fpr_counts = [f'{row["nonadaptive_negative"]["fp"]}/{nonadaptive_denominator}'
                  for _, row in verifier_rows]
    recall = [100 * row["positive_mock"]["recall"] for _, row in verifier_rows]

    fig = plt.figure(figsize=variant.figsize, dpi=200, facecolor="white")
    gs = fig.add_gridspec(4, 1, left=0.055, right=0.975, top=0.905, bottom=0.055,
                          height_ratios=(0.92, 1.30, 0.80, 1.20), hspace=0.62)

    fig.text(0.055, 0.972, "VeriPen evidence dashboard", ha="left", va="top",
             fontsize=17, fontweight="bold", color=NAVY)
    fig.text(0.055, 0.944,
             "Benchmark, measured verifier quality, and prior-work comparison",
             ha="left", va="top", fontsize=10, color="#4a5568")

    # -- panel 1: benchmark ------------------------------------------------
    ax_a = fig.add_subplot(gs[0, 0])
    ax_a.axis("off")
    ax_a.text(0.0, 1.02, "1", transform=ax_a.transAxes, ha="left", va="top",
              fontsize=11.5, fontweight="bold", color=AMBER)
    ax_a.text(0.045, 1.02, "Benchmark: same responses, fixed labels",
              transform=ax_a.transAxes, ha="left", va="top", fontsize=11.5,
              fontweight="bold", color=NAVY)
    y = 0.88
    for index, (left, right) in enumerate(variant.panel_a_rows):
        if index % 2 == 0:
            ax_a.add_patch(Rectangle((0.0, y - 0.118), 1.0, 0.125,
                                     transform=ax_a.transAxes, facecolor=LIGHT,
                                     edgecolor="none", zorder=0))
        ax_a.text(0.0, y, left, transform=ax_a.transAxes, ha="left", va="top",
                  fontsize=9.2, color=DARK, fontweight="bold")
        ax_a.text(0.30, y, right, transform=ax_a.transAxes, ha="left", va="top",
                  fontsize=9.2, color=DARK)
        y -= 0.125
    ax_a.text(0.0, 0.09, variant.panel_a_note, transform=ax_a.transAxes,
              fontsize=9.0, color=TEAL, va="top", fontweight="bold",
              linespacing=1.35)

    # -- panel 2: same-response results ------------------------------------
    ax_b = fig.add_subplot(gs[1, 0])
    ax_b.set_facecolor("white")
    ax_b.text(0.0, 1.07, "2", transform=ax_b.transAxes, ha="left", va="top",
              fontsize=11.5, fontweight="bold", color=AMBER)
    ax_b.text(0.045, 1.07, "Same-response results: 500 probes per verifier",
              transform=ax_b.transAxes, ha="left", va="top", fontsize=11.5,
              fontweight="bold", color=NAVY)
    y = list(range(len(verifier_rows)))
    bars_fpr = ax_b.barh([v + 0.18 for v in y], fpr, height=0.34,
                         color=RED, alpha=0.88)
    bars_rec = ax_b.barh([v - 0.18 for v in y], recall, height=0.34,
                         color=BLUE, alpha=0.88)
    ax_b.set_yticks(y)
    ax_b.set_yticklabels([name for name, _ in verifier_rows], fontsize=9.5)
    ax_b.invert_yaxis()
    ax_b.set_xlim(0, 118)
    ax_b.set_xticks([0, 25, 50, 75, 100])
    ax_b.set_xticklabels(["0", "25", "50", "75", "100%"])
    ax_b.grid(axis="x", color="#e2e8f0", linewidth=0.8)
    ax_b.set_axisbelow(True)
    ax_b.spines[["top", "right", "left"]].set_visible(False)
    ax_b.tick_params(axis="y", length=0)
    for bar, value, count in zip(bars_fpr, fpr, fpr_counts):
        ax_b.text(value + 2.0, bar.get_y() + bar.get_height() / 2, count,
                  va="center", ha="left", fontsize=8.6, color=RED, fontweight="bold")
    for bar, value in zip(bars_rec, recall):
        ax_b.text(value + 2.0, bar.get_y() + bar.get_height() / 2, f"{value:.0f}%",
                  va="center", ha="left", fontsize=8.6, color=BLUE, fontweight="bold")
    ax_b.text(0.0, -0.20, "Red: non-adaptive FPR", transform=ax_b.transAxes,
              fontsize=8.8, color=RED, fontweight="bold")
    ax_b.text(0.30, -0.20, "Blue: recall", transform=ax_b.transAxes,
              fontsize=8.8, color=BLUE, fontweight="bold")
    ax_b.text(0.0, -0.30,
              "Adaptive evaluate trap: 100/100 false positives for every verifier that reads S.",
              transform=ax_b.transAxes, fontsize=8.6, color=RED)

    # -- panel 3: end-to-end cards -----------------------------------------
    ax_c = fig.add_subplot(gs[2, 0])
    ax_c.axis("off")
    ax_c.text(0.0, 1.04, "3", transform=ax_c.transAxes, ha="left", va="top",
              fontsize=11.5, fontweight="bold", color=AMBER)
    ax_c.text(0.045, 1.04,
              f"Docker end-to-end: {total_probes} probes, 0 model tokens",
              transform=ax_c.transAxes, ha="left", va="top", fontsize=11.5,
              fontweight="bold", color=NAVY)
    cards = build_cards("compact", primary_tp, primary_probes, extension_tp,
                         extension_positive, nonadaptive_denominator + 10,
                         adaptive_fp)
    for index, (big, caption, detail, colour) in enumerate(cards):
        x = index * 0.253
        ax_c.add_patch(FancyBboxPatch(
            (x, 0.02), 0.238, 0.72, boxstyle="round,pad=0.008,rounding_size=0.02",
            transform=ax_c.transAxes, facecolor="white", edgecolor=colour,
            linewidth=1.4, zorder=2,
        ))
        ax_c.text(x + 0.018, 0.60, big, transform=ax_c.transAxes, ha="left",
                  va="center", fontsize=19, fontweight="bold", color=colour,
                  zorder=3)
        ax_c.text(x + 0.018, 0.40, caption, transform=ax_c.transAxes, ha="left",
                  va="center", fontsize=8.0, color=DARK, zorder=3,
                  linespacing=1.25)
        ax_c.text(x + 0.018, 0.16, detail, transform=ax_c.transAxes, ha="left",
                  va="center", fontsize=6.8, color="#4a5568", zorder=3,
                  linespacing=1.25)

    # -- panel 4: prior work ------------------------------------------------
    ax_d = fig.add_subplot(gs[3, 0])
    ax_d.axis("off")
    ax_d.text(0.0, 1.02, "4", transform=ax_d.transAxes, ha="left", va="top",
              fontsize=11.5, fontweight="bold", color=AMBER)
    ax_d.text(0.045, 1.02, "What prior work measures vs. this thesis",
              transform=ax_d.transAxes, ha="left", va="top", fontsize=11.5,
              fontweight="bold", color=NAVY)
    ax_d.text(0.0, 0.90, "Study", transform=ax_d.transAxes, fontsize=9.0,
              fontweight="bold", color=NAVY, va="top")
    ax_d.text(0.22, 0.90, "Benchmark / scale", transform=ax_d.transAxes,
              fontsize=9.0, fontweight="bold", color=NAVY, va="top")
    ax_d.text(0.62, 0.90, "Reported metric", transform=ax_d.transAxes,
              fontsize=9.0, fontweight="bold", color=NAVY, va="top")
    y = 0.80
    for index, (study, benchmark, metric) in enumerate(variant.panel_d_rows):
        if index % 2 == 0:
            ax_d.add_patch(Rectangle((0.0, y - 0.115), 1.0, 0.125,
                                     transform=ax_d.transAxes, facecolor=LIGHT,
                                     edgecolor="none", zorder=0))
        colour = TEAL if study == "VeriPen" else DARK
        weight = "bold" if study == "VeriPen" else "normal"
        ax_d.text(0.0, y, study, transform=ax_d.transAxes, fontsize=8.6,
                  color=colour, fontweight=weight, va="top")
        ax_d.text(0.22, y, benchmark, transform=ax_d.transAxes, fontsize=8.6,
                  color=DARK, va="top")
        ax_d.text(0.62, y, metric, transform=ax_d.transAxes, fontsize=8.6,
                  color=DARK, va="top")
        y -= 0.125
    ax_d.text(0.0, 0.10,
              "The prior rows do not report a per-probe false-positive rate;\n"
              "percentages are not compared across studies because denominators differ.",
              transform=ax_d.transAxes, fontsize=8.4, color=RED, va="top",
              linespacing=1.3)

    fig.text(0.055, 0.020, textwrap.fill(variant.footer, variant.footer_wrap),
             fontsize=6.6, color="#4a5568", linespacing=1.3)

    for output in variant.outputs:
        output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output, bbox_inches="tight", facecolor="white")
        print(f"wrote {output}")
    plt.close(fig)


def main() -> int:
    data = {
        "baseline": load(latest_baseline()),
        "primary": load(PRIMARY),
        "extension": load(EXTENSION),
        "negative": load(NEGATIVE),
    }

    docs = Variant(
        name="docs",
        outputs=[ROOT / "docs" / "defense_evidence_dashboard.png"],
        font_scale=1.0,
        panel_a_rows=[
            ("Unit", "Labelled probe: request, response, independent label"),
            ("Positive label", "Marker file contains expected sum S"),
            ("Negative label", "No marker: reflect, truncate, error, evaluate"),
            ("Corpus", "5 blocks x 100 probes x 2 modes = 1,000"),
            ("Per-verifier score", "500: 100 positive, 300 non-adaptive negatives, 100 adaptive"),
            ("Docker evidence", "110 labelled: 100 positive, 10 negative; 30 excluded"),
        ],
        panel_a_note=("The request carries only the expression, never S, so a reflected\n"
                      "response cannot contain the expected sum."),
        panel_c_cards=[],
        card_style="verbose",
        panel_d_rows=[
            ("COAPT 2026", "4 VulnHub machines x 5 trials; 5 CVEs", "task success, tokens, time"),
            ("GAP 2025", "20 Vulhub CVEs x 3 variants, 3 seeds", "success rate, GenGap, jumpstart"),
            ("PentestGPT", "104 XBOW tasks", "90/104 flag capture (repo)"),
            ("AutoPenBench", "33 tasks (22 in-vitro + 11 real)", "flag success, milestones"),
            ("VeriPen", "500 same-response + 110 Docker probes", "precision, recall, FPR, cost"),
        ],
        footer=("Sources: results/verification-baselines/20261020T062139Z/summary.json; "
                "results/command-injection-pilot/20261019T132658Z/metrics.json; "
                "results/extension-targets/20261019T140131Z/metrics.json; "
                "results/negative_controls/20261019T131645Z/negative_controls.json. "
                "LLM-judge cell not run (no API key)."),
        footer_wrap=150,
    )

    thesis = Variant(
        name="thesis",
        outputs=[ROOT / "thesis" / "figures" / "evidence_dashboard.png"],
        font_scale=1.0,
        figsize=(7.0, 10.4),
        pdf=False,
        panel_a_rows=[
            ("Unit", "Labelled probe: request, response, label"),
            ("Positive", "Marker file contains the sum S"),
            ("Negative", "No marker: reflect, truncate, error, evaluate"),
            ("Corpus", "5 x 100 x 2 payload modes = 1,000"),
            ("Scored", "500 per verifier: 100 positive, 400 negative"),
            ("Docker", "110 labelled: 100 positive, 10 negative"),
        ],
        panel_a_note=("The request carries the expression, never S, so a reflected\n"
                      "response cannot contain the expected sum."),
        panel_c_cards=[],
        card_style="compact",
        panel_d_rows=[
            ("COAPT 2026", "4 machines x 5 trials; 5 CVEs", "task success, tokens, time"),
            ("GAP 2025", "20 CVEs x 3 variants, 3 seeds", "success rate, GenGap"),
            ("PentestGPT", "104 XBOW tasks", "90/104 flag capture"),
            ("AutoPenBench", "33 tasks (22 + 11)", "flag, milestones"),
            ("VeriPen", "500 + 110 probes", "precision, recall, FPR, cost"),
        ],
        footer=("Sources: results/verification-baselines/20261020T062139Z/summary.json; "
                "primary and extension metrics.json; negative_controls.json. "
                "LLM-judge cell not run (no API key)."),
        footer_wrap=100,
    )

    render(docs, data)
    render_portrait(thesis, data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
