# LLM runbook

This is the execution plan for the two LLM cells (llm_structured and
llm_raw). The cells were executed with Gemini 3.1 Flash-Lite at temperature
zero; the results are in results/ablation/gemini-final-160/. This document
describes how to re-run them if needed.

## 1. Key

The key is account-bound.  Do not commit `.env`; it is already gitignored.

Groq (selected):

1. Sign in at <https://console.groq.com/keys>.
2. Create an API key.
3. Put it in `C:\veripen\.env`:

   ```dotenv
   VERIPEN_LLM_MODEL=groq/openai/gpt-oss-120b
   VERIPEN_LLM_API_KEY=gsk_...
   ```

4. Keep the key out of the thesis, logs, and chat if possible.  If it is ever
   pasted into a chat, rotate it afterwards.

Alternative: Google AI Studio, <https://aistudio.google.com/apikey>, with
`VERIPEN_LLM_MODEL=gemini/gemini-2.5-flash`.  Gemini has stronger JSON following
and a different free-tier token budget; use it if Groq returns HTTP 429.

## 2. Masked preflight (no Docker)

```bash
wsl -d Ubuntu --cd /mnt/c/veripen -- .venv/bin/python scripts/llm_preflight.py
```

This prints a masked key, one tiny completion, one real Agent Red claim, and two
synthetic judge checks (a canary-bearing positive and an echo negative).  It
fails before any experiment if the key, model id, provider, or judge JSON path is
wrong.

## 3. Smoke test (8 Docker runs)

```bash
wsl -d Ubuntu --cd /mnt/c/veripen -- .venv/bin/veripen run \
  --config configs/experiments/llm_ablation_smoke.yaml \
  --start-targets \
  --model groq/openai/gpt-oss-120b
```

This exercises all four conditions, both verifiers, and both primary targets.
Inspect `summaries.jsonl` and `steps.jsonl` before scaling.  A planner error is a
real result and must not be replaced by a heuristic fallback; the config sets
`fallback_on_error: false`.

## 4. Full four-condition ablation (160 runs)

```bash
wsl -d Ubuntu --cd /mnt/c/veripen -- .venv/bin/veripen run \
  --config configs/experiments/ablation.yaml \
  --start-targets \
  --model groq/openai/gpt-oss-120b
```

Design: 2 targets × 4 conditions × 20 runs = 160 runs, max 6 steps.  The planner
is the same LLM in every cell; only the verifier and feedback channel change.
The LLM-judge feedback now carries `LLM_REJECTED` and the judge's own reason; it
does not carry the deterministic sum-match flag.

If the provider returns 429, stop.  Do not silently reduce the sample.  Either
wait for the quota window, switch to Gemini, or run a smaller pre-specified
sample and label it as reduced in the thesis.

## 5. Same-response LLM judge (500 calls)

```bash
wsl -d Ubuntu --cd /mnt/c/veripen -- .venv/bin/python \
  scripts/verification_baselines.py --probes 100 --llm-judge
```

This scores the judge on the same 500 expression-mode responses used for the
deterministic same-response table.  If the token budget is too small, use
`--probes 20` (100 judged probes) and report the reduced denominator; never
impute the missing 400.

## 6. LLM-side determinism (100 calls)

```bash
wsl -d Ubuntu --cd /mnt/c/veripen -- .venv/bin/python \
  scripts/determinism_check.py --probes 100 --repeats 20 \
  --llm-judge --llm-probes-per-block 4 --llm-repeats 5
```

The 80,000 deterministic evaluations still run; the LLM judge is repeated five
times on four identical responses per block (100 calls).  Report flips and
errors separately.  A stable-but-wrong verdict is not evidence of soundness.

## 7. Feedback loop on S2-057 (20 runs)

```bash
wsl -d Ubuntu --cd /mnt/c/veripen -- .venv/bin/veripen run \
  --config configs/experiments/llm_loop.yaml \
  --start-targets \
  --model groq/openai/gpt-oss-120b
```

This compares structured and raw feedback with the deterministic verifier
isolated, so the loop metric is not confounded by a nondeterministic judge.
Analyze the traces with `scripts/loop_analysis.py`.

## 8. Analyze and rebuild

```bash
wsl -d Ubuntu --cd /mnt/c/veripen -- .venv/bin/veripen analyze \
  --results results/ablation/<stamp> \
  --json results/ablation/<stamp>/metrics.json \
  --plots results/ablation/<stamp>/plots

wsl -d Ubuntu -- bash /mnt/c/veripen/scripts/build_thesis.sh
```

Only after the real numbers exist should Chapter 5, the abstract, Appendix E,
the dashboard, and the README move the LLM cells from “not run” to measured.
