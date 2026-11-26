# Proposal-to-Implementation Alignment

This table maps the proposal's claims to the code and states what is complete,
what is experimental, and what remains for the final thesis.

| Proposal element | Implementation | Status |
|---|---|---|
| Attacker–Verifier Separation model `M=⟨S,A,T,O⟩` | `docs/threat_model.md`, `oracles/canary.py`, `agents/` | Formal model documented; the code implements the oracle half. |
| Agent Red via `litellm` at low temperature | `agents/llm.py` | Complete; requires an API key. Heuristic planner is the offline fallback. |
| Agent Blue non-generative oracle | `oracles/canary.py` | Complete for command injection; generic expression path for PHP/OGNL/Groovy. |
| `ExploitClaim` schema | `core/schemas.py` | Complete; `{CMD}` is enforced. |
| Canary `S = X + Y` | `core/nonces.py` | Complete; expression substitution and leak guard. |
| Three-valued verdict | `Verdict` enum | `VERIFIED`, `CANARY_ECHO_ONLY`, `CANARY_ABSENT`, plus `ERROR`. |
| Structured telemetry | `Feedback`, `recommended_action` | Complete. |
| POST/header/JSON dispatch | `core/http.py` | Complete for the implemented points; header and URL-path probes use `curl` when available, with `httpx` as the control backend (see deviations). |
| Oracle router by vulnerability type | `VulnerabilityType` + target templates | Complete in the simple sense: the type selects the expression language; framework-specific wrapping is in target templates. |
| Only command-injection path evaluated | `pilot.yaml`, `ablation.yaml` | Primary analysis is ThinkPHP + PHP-CGI; other targets are extension-only. |
| Five Vulhub targets + reflection trap | `benchmarks/targets.py`, `docker/` | Images pinned; local trap implemented. S2-045 and Elasticsearch verified end-to-end; S2-057 is a documented negative case on the pinned image. |
| Nested four-condition ablation | `ExperimentConfig.conditions`, `harness.py` | Complete. |
| Per-probe JSONL with claim, verdict, code, feedback, hash, tokens, latency, canary | `RunStep`, harness | Complete. Ground truth is an additional field. |
| FPR, recall, rejection precision, loops, tokens, latency | `benchmarks/metrics.py`; `scripts/verification_baselines.py` | Complete; the same-response verifier comparison is in the latter. |
| McNemar, Wilcoxon, GLMM | `analysis/stats.py` | McNemar/Wilcoxon/GLMM (exploratory) implemented. |
| Reproducible benchmark dataset | `results/` layout, configs, docs | Generated; canonical runs are listed in `results/README.md`. |
| Open-source implementation | this repository | Complete; license declared MIT in `pyproject.toml`. |
| Timeline/budget | proposal Chapter 4 | Thesis planning chapter integrates it; no code. |

## Deliberate deviations

1. **Expression substitution instead of literal sum.** The proposal says the
   oracle substitutes `S` into `{CMD}`. Substituting the literal sum would make
   reflection traps trivially succeed. The implementation substitutes
   `$((X+Y))` (or the language equivalent) and enforces that `S` never appears in
   the request. This is a correction, not an implementation shortcut; it changes
   the soundness argument and is documented in `docs/threat_model.md`.
2. **Header and path dispatch use `curl` when available.** The proposal mentions
   `curl` to bypass header encoding. Integration confirmed the need: the S2-045
   container commits a chunked response and then closes the connection while its
   error handler runs, and S2-057 returns the OGNL result in a `Location` header.
   Header and URL-path probes therefore shell out to `curl` when it is installed,
   with `httpx` retained as the control backend for query, form, and raw-body
   sinks. The oracle scans response headers as well as the body. This is
   documented with the extension results in the evaluation chapter.
3. **Ground truth added.** The proposal did not specify how "executed" is
   established independently. The harness adds a marker-file check inside the
   target container. This addresses a methodological gap rather than changing the
   oracle.
4. **Only two primary targets.** The proposal lists five targets but says only
   the command-injection path is evaluated. The primary quantitative analysis
   uses the two PHP command-injection targets; the Java targets are extension
   studies because their canary propagation is more complex and less controlled.
5. **GLMM demoted to exploratory.** With 5--6 clusters (and only 2 primary
   targets), a random-intercept GLMM is not stable. The thesis reports paired
   tests and descriptive intervals as primary, with the GLMM as exploratory.

## Status and Remaining Work (26 November 2026)

Completed:

- The formal Attacker–Verifier Separation model is documented.
- The deterministic cells of the ablation are run (80 probes total) and the
  primary and extension tables and figures are populated; the negative controls
  ran at 100 probes per block.
- The LLM cells (`llm_structured`, `llm_raw`) were executed with Gemini 3.1
  Flash-Lite at temperature zero = 80 runs (40 per condition), 162 probes, 159
  labelled true positives, zero false positives in every cell.
- The S2-045 and Elasticsearch payload templates are validated end-to-end;
  S2-057 is documented as a negative case on the pinned image.
- The same-response verification baseline was executed on the 500-probe
  corpus, including the LLM-judge cell with 401 valid verdicts (99 calls
  errored on rate limits).
- The determinism check re-evaluated each of the 1,000 benchmark responses
  twenty times with every deterministic verifier (80,000 evaluations), zero
  verdict flips. The LLM-judge determinism check was attempted but all judge
  calls errored on provider rate limits.
- The loop analysis was executed on struts2-s2057 with the LLM planner across
  det_structured and det_raw conditions: 16 runs completed (10 det_structured,
  6 det_raw), mean 3.94 steps per run (max 4), all 63 probes returned
  CANARY_ECHO_ONLY except one CANARY_ABSENT.
- The manuscript is written and compiles to `thesis/main.pdf` (50+ pages, zero
  warnings, zero overfull boxes).

Remaining optional items:

- Rebuild S2-057 with the documented vulnerable configuration to convert it
  from a negative extension case into a positive one.
- Optional: target-side `execve` instrumentation for a ground truth stronger
  than the marker file.
- Optional: full response capture with a redaction policy for the artifact.
- Optional: record Docker image digests next to the tags.
