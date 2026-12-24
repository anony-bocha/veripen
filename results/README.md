# Results

Each experiment writes an immutable, timestamped directory containing the
config, per-step records, run summaries, the derived metrics, and (for harness
runs) plots. The thesis tables and figures come from the **canonical** runs
below; older exploratory runs are kept for provenance but are not cited.

## Canonical runs (used in the thesis)

| Directory | What it is | Key numbers |
|---|---|---|
| `command-injection-pilot/20261019T132658Z/` | Primary deterministic ablation on ThinkPHP 5.0.23 and PHP-CGI 5.4.1, 20 runs per target and condition | 80 probes, 80 TP, precision/recall 1.0, 0 tokens, ~0.42 s/run |
| `extension-targets/20261019T140131Z/` | Extension study: S2-045, Elasticsearch 1.4.2, S2-057, 10 runs each | 20 TP + 10 TN, 0 FP/FN; S2-057 negative case |
| `ablation/gemini-final-160/` | Four-condition generative-planner ablation using Gemini 3.1 Flash-Lite, temperature 0 | 160 runs, 162 probes, 159 labelled TP, 0 probe-level FP/FN, 3 unlabelled infrastructure probes |
| `negative_controls/20261019T131645Z/` | Local stress test, 100 probes per block | mock 100/100; reflect/truncate/error 0 verified; evaluate 100/100 false positives (adaptive limitation) |
| `verification-baselines/20261103T081904Z/` | Same-response verifier comparison, 5 blocks x 100 probes x 2 payload modes | VeriPen 100/100 recall and 0/300 non-adaptive FP; literal-sum, 19-digit, and HTTP-2xx baselines 200/300 FP; keyword 0/100 recall and 100/300 FP; evaluate 100/100 for the sum-reading verifiers (keyword 0/100 with zero recall) |
| `llm-loop-s2057/20261105T122540Z/` | LLM-planner loop check on struts2-s2057 | 16 runs, mean 3.94 steps/run, 13 of 63 probes repeated a payload |
| `determinism/20261103T095548Z` | Determinism comparison across repeated invocations | 80,000 evaluations, 0 verdict flips for deterministic verifiers |

## Superseded exploratory runs

Kept only as provenance; do not cite.

- `command-injection-pilot/20261019T132616Z/` — earlier short pilot before the
  curl header backend and header scanning were added.
- `extension-targets/20261019T135222Z/` — interrupted extension attempt; no
  `metrics.json`.
- `negative_controls/20261019T131611Z/` — smaller control run before the final
  100-probe blocks.

## File layout

- `config.json` — the resolved experiment configuration (targets, conditions,
  run count, model settings).
- `steps.jsonl` — one JSON object per probe with the claim, verdict, rejection
  code, feedback, response hash, latency, tokens, and ground-truth label.
- `summaries.jsonl` — one JSON object per run with its outcome and totals.
- `metrics.json` — confusion matrices, precision/recall, loop and cost metrics
  aggregated by `(target, condition)`.
- `plots/` — generated figures; the two embedded in the manuscript are also
  copied to `thesis/figures/`.

### Geminal ablation note

The `gemini-final-160/` ablation contains no labelled negative probes. Its
false-positive rate is therefore **undefined**, not zero. The three unlabelled
probes are documented infrastructure events and are excluded from the labelled
confusion matrix.

`verification-baselines/` directories are produced by
`scripts/verification_baselines.py`. They contain `summary.json`,
`probes.jsonl`, and `verification_baselines.png`; the experiment uses only local
servers and does not need Docker or an LLM key.

`negative_controls/` directories contain a single `negative_controls.json`
instead of JSONL files because they are produced by
`scripts/negative_controls.py` rather than the main harness.
