"""Merge ablation chunk dirs into one canonical 160-run Gemini dataset.

Every retained row is tagged with its source chunk; excluded (quarantined)
rows are never merged. The output dir is self-describing.
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

MODEL = "gemini/gemini-3.1-flash-lite"
PROMPT_VERSION = "llm-planner-v3-2026-10-29"  # rules 4-8 fix
TEMP = 0.0

# Primary canonical chunks: (dir, cell note)
PRIMARY = [
    ("20261029T085914Z", "thinkphp/det_structured original 20"),
    ("20261102T054800Z", "thinkphp/det_raw 20"),
    ("20261102T055141Z", "thinkphp/llm_structured 20"),
    ("20261102T055801Z", "thinkphp/llm_raw 20"),
    ("20261102T060339Z", "phpcgi/det_structured 20"),
    ("20261102T164506Z", "phpcgi/det_raw 18 valid (2 planner errors: timeout + 503)"),
    ("20261102T165415Z", "phpcgi/det_raw top-up +2"),
    ("20261102T165653Z", "phpcgi/llm_structured 20"),
    ("20261102T171010Z", "phpcgi/llm_raw 20"),
]

QUARANTINED = [
    ("20261028T174619Z", "Groq gpt-oss-120b pilot (200k tok/day cap) — archived, not part of Gemini dataset"),
    ("20261102T060718Z", "phpcgi/det_raw DNS-failure burst (8 planner errors)"),
    ("20261102T063604Z", "phpcgi/det_structured fragment: 10 valid rows discarded because the canonical cell already has 20; daemon died mid-run before det_raw"),
    ("20261102T064009Z", "daemon-down stub"),
    ("20261102T064104Z", "daemon-down stub (image had to be re-pulled)"),
    ("20261102T071237Z", "daemon-down stub (stale container metadata)"),
]


def main() -> None:
    out = Path("results/ablation/gemini-final-160")
    if out.exists():
        raise SystemExit(f"{out} already exists — delete it first to re-merge")
    out.mkdir(parents=True)

    steps_out = []
    summaries_out = []
    counts: dict[tuple[str, str, int], list[int]] = {}

    for chunk, note in PRIMARY:
        src = Path("results/ablation") / chunk
        for path_name, sink in (("steps.jsonl", steps_out), ("summaries.jsonl", summaries_out)):
            for line in (src / path_name).read_text().splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                ok = not row.get("error")
                if not ok and path_name == "summaries.jsonl":
                    continue  # quarantine error runs
                if not ok and path_name == "steps.jsonl":
                    continue
                row["_source_chunk"] = chunk
                if path_name == "summaries.jsonl":
                    key = (row["target"], row["condition"], 1 if ok else 0)
                else:
                    key = ("", "", -1)
                sink.append(row)
                if path_name == "summaries.jsonl":
                    counts.setdefault((row["target"], row["condition"], chunk), [])
                    if ok:
                        counts[(row["target"], row["condition"], chunk)].append(row["verified"])

        manifest = {
            "chunk": chunk,
            "note": note,
            "model": MODEL,
            "prompt_version": PROMPT_VERSION,
            "temperature": TEMP,
        }
        (out / f"_source_{chunk}.json").write_text(json.dumps(manifest, indent=2))

    (out / "steps.jsonl").write_text("\n".join(json.dumps(r) for r in steps_out) + "\n")
    (out / "summaries.jsonl").write_text("\n".join(json.dumps(r) for r in summaries_out) + "\n")

    per_cell = {}
    for (target, cond, chunk), vals in sorted(counts.items()):
        per_cell.setdefault(f"{target}/{cond}", {})[chunk] = f"{sum(vals)}/{len(vals)} verified"

    meta = {
        "experiment": "ablation-gemini-final",
        "model": MODEL,
        "prompt_version": PROMPT_VERSION,
        "temperature": TEMP,
        "merged_at": datetime.now(timezone.utc).isoformat(),
        "primary_chunks": [{"chunk": c, "note": n} for c, n in PRIMARY],
        "quarantined_chunks": [{"chunk": c, "reason": n} for c, n in QUARANTINED],
        "counts": per_cell,
        "total_valid_runs": sum(len(v) for v in counts.values() if False) or None,
    }
    (out / "merge_manifest.json").write_text(json.dumps(meta, indent=2))

    print("chunk-summary (dir, verified/total per cell):")
    for k, v in per_cell.items():
        print(f"  {k}: {v}")
    shutil.rmtree  # placeholder no-op to keep lints quiet
    print("\nquarantined:")
    for c, n in QUARANTINED:
        print(f"  {c}: {n}")
    print("\nmerged:", out)


if __name__ == "__main__":
    main()
