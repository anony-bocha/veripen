"""Statistical analysis helpers for the VeriPen evaluation.

The functions are intentionally small and explicit.  They consume the JSONL
records produced by the harness and use scipy/statsmodels only when the relevant
analysis is requested, so the oracle and demo can run with the minimal
dependency set.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Any, Iterable, Sequence

_CONDITION_RE = re.compile(r"-(det_structured|det_raw|llm_structured|llm_raw)-(\d+)-")


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total == 0:
        return (0.0, 0.0)
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denominator
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def mcnemar_test(
    condition_a: Sequence[bool],
    condition_b: Sequence[bool],
) -> dict[str, Any]:
    """Exact McNemar test for paired binary outcomes."""
    if len(condition_a) != len(condition_b):
        raise ValueError("paired outcomes must have the same length")
    b = sum(1 for a, c in zip(condition_a, condition_b) if (not a) and c)
    c = sum(1 for a, d in zip(condition_a, condition_b) if a and (not d))
    n = b + c
    if n == 0:
        return {"b": b, "c": c, "statistic": 0.0, "p_value": 1.0, "method": "exact"}
    try:
        from scipy.stats import binomtest

        result = binomtest(min(b, c), n, 0.5, alternative="two-sided")
        p_value = float(result.pvalue)
    except ImportError:  # pragma: no cover
        # Exact two-sided binomial fallback without scipy.  The exact p-value is
        # twice the smaller tail, capped at 1.  A normal approximation is
        # deliberately avoided here because it is poor for the small paired
        # samples used in the pilot.
        from math import comb

        tail = sum(comb(n, k) for k in range(0, min(b, c) + 1)) / (2**n)
        p_value = min(1.0, 2.0 * tail)
    return {
        "b": b,
        "c": c,
        "n": n,
        "statistic": float((abs(b - c) - 1) ** 2 / n) if n else 0.0,
        "p_value": p_value,
        "method": "exact_binomial",
    }


def wilcoxon_test(
    condition_a: Sequence[float],
    condition_b: Sequence[float],
) -> dict[str, Any]:
    if len(condition_a) != len(condition_b):
        raise ValueError("paired samples must have the same length")
    try:
        from scipy.stats import wilcoxon

        result = wilcoxon(condition_a, condition_b, zero_method="wilcox", alternative="two-sided")
        return {
            "statistic": float(result.statistic),
            "p_value": float(result.pvalue),
            "method": "wilcoxon_signed_rank",
            "n": len(condition_a),
        }
    except ImportError:  # pragma: no cover
        return {"error": "scipy is not installed", "n": len(condition_a)}
    except ValueError as exc:
        return {"error": str(exc), "n": len(condition_a)}


def _run_index(run_id: str) -> int | None:
    match = _CONDITION_RE.search(run_id)
    if match:
        return int(match.group(2))
    return None


def _condition(run_id: str) -> str | None:
    match = _CONDITION_RE.search(run_id)
    return match.group(1) if match else None


def pair_summaries(
    summaries: Iterable[dict[str, Any]],
    condition_a: str,
    condition_b: str,
    *,
    metric: str = "ground_truth_verified",
) -> tuple[list[bool], list[bool]]:
    """Pair run summaries by target and run index.

    The harness writes one summary per target/condition/run.  Run IDs contain the
    condition and the zero-padded run index, which gives a deterministic pairing
    without relying on wall-clock ordering.
    """
    by_key: dict[tuple[str, int], dict[str, dict[str, Any]]] = defaultdict(dict)
    for summary in summaries:
        run_id = str(summary.get("run_id", ""))
        condition = _condition(run_id)
        index = _run_index(run_id)
        if condition not in {condition_a, condition_b} or index is None:
            continue
        by_key[(str(summary.get("target")), index)][condition] = summary

    a: list[bool] = []
    b: list[bool] = []
    for pair in by_key.values():
        if condition_a in pair and condition_b in pair:
            a.append(bool(pair[condition_a].get(metric)))
            b.append(bool(pair[condition_b].get(metric)))
    return a, b


def fit_glmm_logit(
    records: Sequence[dict[str, Any]],
    *,
    outcome: str = "success",
    formula: str | None = None,
) -> dict[str, Any]:
    """Fit a Bayesian binomial mixed model with a random intercept per target.

    ``records`` should have ``success`` (0/1), ``condition``, and ``target``.
    The proposal's design has only 5--6 target clusters, so this is reported as
    exploratory and must be interpreted cautiously.
    """
    try:
        import pandas as pd
        from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM
    except ImportError:  # pragma: no cover
        return {"error": "pandas/statsmodels are not installed"}

    frame = pd.DataFrame(records)
    if frame.empty or "target" not in frame or "condition" not in frame:
        return {"error": "records must include target and condition"}
    frame[outcome] = frame[outcome].astype(int)
    formula = formula or f"{outcome} ~ C(condition)"
    try:
        model = BinomialBayesMixedGLM.from_formula(
            formula,
            vc_formulas={"target": "0 + C(target)"},
            data=frame,
        )
        result = model.fit_vb()
        summary = result.summary()
        summary_text = str(summary)
        if hasattr(result.params, "items"):
            params_out = {str(k): float(v) for k, v in result.params.items()}
        else:
            params_out = {f"param_{i}": float(v) for i, v in enumerate(result.params)}
        return {
            "formula": formula,
            "summary": summary_text,
            "params": params_out,
            "method": "binomial_bayes_mixed_glm",
            "n_targets": int(frame["target"].nunique()),
            "n_obs": int(len(frame)),
        }
    except Exception as exc:  # pragma: no cover - numerical convergence varies
        return {"error": f"GLMM failed: {type(exc).__name__}: {exc}"}


def condition_summary_table(metrics: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for condition, values in sorted(metrics.items()):
        rows.append(
            {
                "condition": condition,
                "probes": values.get("probes"),
                "labelled": values.get("labelled_probes"),
                "precision": values.get("precision"),
                "recall": values.get("recall"),
                "fpr": values.get("false_positive_rate"),
                "rejection_precision": values.get("rejection_precision"),
                "mean_steps": values.get("mean_steps_per_run"),
            }
        )
    return rows
