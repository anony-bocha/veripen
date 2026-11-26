"""Compute per-cell means for the thesis ablation table."""
import collections
import json
from pathlib import Path

runs = [
    json.loads(line)
    for line in open("results/ablation/gemini-final-160/summaries.jsonl")
    if line.strip()
]
cell = collections.defaultdict(list)
for r in runs:
    if not r.get("error"):
        cell[(r["target"], r["condition"])].append(r)

out = {}
print("| cell | n | tokens_in/run | tokens_out/run | duration_s/run | steps/run |")
for key, rs in sorted(cell.items()):
    n = len(rs)
    ti = sum(r["tokens_in"] for r in rs) / n
    to = sum(r["tokens_out"] for r in rs) / n
    du = sum(r["duration_s"] for r in rs) / n
    st = sum(r["steps"] for r in rs) / n
    out[f"{key[0]}/{key[1]}"] = {
        "n": n,
        "tokens_in_per_run": round(ti, 1),
        "tokens_out_per_run": round(to, 1),
        "duration_s_per_run": round(du, 2),
        "steps_per_run": round(st, 3),
    }
    print(f"| {key[0]} / {key[1]} | {n} | {ti:.1f} | {to:.1f} | {du:.2f} | {st:.3f} |")

artifact = Path("results/ablation/gemini-final-160/analysis_summary.json")
data = json.loads(artifact.read_text())
data["per_cell_means"] = out
artifact.write_text(json.dumps(data, indent=2))
print("\nupdated analysis_summary.json with per_cell_means")
