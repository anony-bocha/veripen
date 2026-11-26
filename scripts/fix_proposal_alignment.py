with open("/mnt/c/veripen/docs/proposal_alignment.md", "r") as f:
    c = f.read()

old = """## Status and Remaining Work (19 October 2026)

Completed:

- The deterministic cells of the ablation are run (80 probes total) and the
  primary and extension tables and figures are populated; the negative controls
  ran at 100 probes per block.
- The S2-045 and Elasticsearch payload templates are validated end-to-end;
  S2-057 is documented as a negative case on the pinned image.
- The manuscript is written and compiles to `thesis/main.pdf` (50 pages, zero
  warnings, zero overfull boxes).

Blocked or optional:

- Run the `llm_structured` and `llm_raw` cells of the ablation. Blocked on a
  cloud LLM API key (and `pip install -e ".[llm]"`). The prompts, schemas, judge
  parsing, and analysis paths are implemented and unit tested.
- Rebuild S2-057 with the documented vulnerable configuration to convert it from
  a negative extension case into a positive one.
- Optional: target-side `execve` instrumentation for a ground truth stronger
  than the marker file.
- Optional: full response capture with a redaction policy for the artifact.
- Optional: record Docker image digests next to the tags."""

new = """## Status and Remaining Work (26 November 2026)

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
- Optional: record Docker image digests next to the tags."""

if old in c:
    c = c.replace(old, new)
    with open("/mnt/c/veripen/docs/proposal_alignment.md", "w") as f:
        f.write(c)
    print("proposal_alignment.md FIXED")
else:
    print("proposal_alignment.md: old text not found")
