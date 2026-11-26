# Thesis Manuscript

This directory contains the LaTeX manuscript for the VeriPen thesis
(70 pages, `main.pdf`).

## Compile

The manuscript is written for pdfLaTeX and should compile in Overleaf with the
default TeX Live distribution. From a local TeX installation:

```bash
cd thesis
pdflatex main
bibtex main
pdflatex main
pdflatex main
```

The laptop used for the experiments does not have a system TeX installation, so
TinyTeX was installed inside WSL2 Ubuntu. The helper scripts used for this build
are:

```bash
# install TinyTeX (once)
wsl -d Ubuntu -- bash -lc 'curl -fsSL https://yihui.org/tinytex/install-bin-unix.sh | sh'

# install missing packages until the document compiles
wsl -d Ubuntu -- bash /mnt/c/veripen/scripts/fix_tex.sh

# final three-pass build (bibtex + two pdflatex passes)
wsl -d Ubuntu -- bash /mnt/c/veripen/scripts/build_thesis.sh
```

`fix_tex.sh` stops when `main.pdf` is produced; `build_thesis.sh` reports
undefined citations, fatal errors, warnings, and overfull boxes. The committed
`main.pdf` was produced with zero warnings and zero overfull boxes.

## Structure

- `main.tex` — title page, front matter, chapter imports, bibliography.
- `chapters/` — introduction, literature review, methodology, implementation,
  evaluation, conclusion.
- `appendices/` — schema, failure diagnostic, reproducibility checklist and
  artifact index, the one-page defence evidence summary, and the proposal
  compliance matrix.
- `references.bib` — the 27 references used in the chapters, including the
  proposal's core references and the recent COAPT, GAP, APRIL, VulAgent,
  SqliGPT, PentestGPT v2, AWE, and CyberExplorer systems.

## Results status

The evaluation chapter is populated with measured results. The deterministic
cells of the ablation are complete for the two primary targets (20 runs per
target and condition), the extension study is complete for S2-045,
Elasticsearch, and S2-057 (10 runs per target), the negative controls are
complete (100 probes per trap mode), and the same-response baseline comparison
is complete (1,000 local probes). A determinism check re-evaluated every response
twenty times (80,000 evaluations, zero verdict flips), and a trace-derived loop
analysis measured the only multi-step target (S2-057: 4.0 probes per run, 0/40
repeated payloads). The full four-cell ablation was subsequently re-executed
with the generative planner at temperature 0 (Gemini 3.1 Flash-Lite); the
generative stage is reported in the evaluation chapter's ablation section
(Table `tab:llm-ablation`): 159/159 labelled probes verified, zero false
positives. The PentestAgent-style LLM-judge benchmark and the judge
determinism rows remain the open cells.

To reproduce the deterministic tables:

```bash
cd /mnt/c/veripen
veripen run --config configs/experiments/pilot.yaml --start-targets \
  --runs 20 --condition det_structured --condition det_raw
veripen run --config configs/experiments/extension.yaml --start-targets
veripen analyze --results results/command-injection-pilot/<timestamp> \
  --json metrics.json --plots plots \
  --pair det_structured det_raw
.venv/bin/python scripts/verification_baselines.py --probes 100
.venv/bin/python scripts/determinism_check.py --probes 100 --repeats 20
.venv/bin/python scripts/loop_analysis.py \
  --steps results/command-injection-pilot/<timestamp>/steps.jsonl \
  --steps results/extension-targets/<timestamp>/steps.jsonl
.venv/bin/python scripts/evidence_dashboard.py
```

The last command regenerates the defence visual from the result artifacts: a
slide handout in `docs/defense_evidence_dashboard.pdf` and the appendix figure
`figures/evidence_dashboard.png` used in Appendix D.

The numbers in `metrics.json` map directly to the tables in
`chapters/05_evaluation.tex`: `tp`, `fp`, `fn`, `tn`, `precision`, `recall`,
`false_positive_rate`, `rejection_precision`, `mean_steps_per_run`, and the token
totals in `summaries.jsonl`.

## Where the examiner's questions are answered

| Question | Where |
|---|---|
| What is our contribution? | Table 1.1 (promise, gap, artefact, evidence, status) and Section 6.2 |
| What did we improve relative to prior work? | Table 2.1 (failure mode, countermeasure, measured effect) in Section 2.3 |
| What is our benchmark? | Table 5.6 (benchmark definition) and Section 5.6 |
| What metrics did we measure? | Table 5.9 (RQ, metric, measured value, evidence location) |
| How do we compare with others, visually? | Table 2.2 (prior work, inspected code), Table 2.3 (surveyed systems), Figure 5.3 (same-response results), Figure D.1 (one-page evidence summary) |
| Which research gaps are closed? | Section 2.6 (status of each gap, including the two that remain open) |
| Did we deliver everything in the proposal? | Appendix E (29-row proposal compliance matrix, with deviations recorded) |

## Notes

- The abstract and evaluation chapter deliberately distinguish the analytical
  false-positive bound from the empirical estimate. Do not replace the former with
  the latter.
- The `evaluate` reflection trap is a limitation, not a target the oracle is
  expected to reject. Keep it in the discussion.
- The original proposal says the oracle substitutes `S` into `{CMD}`. The
  implementation and the thesis methodology substitute an expression that
  computes `S`; this is explained in Chapter 3 and the implementation chapter.
  The same-response benchmark labels the literal-`S` variant as the ``proposal''
  baseline and shows why the expression substitution is necessary.
- The GLMM is exploratory because the cluster count is small. Do not present it
  as the primary inferential result.
