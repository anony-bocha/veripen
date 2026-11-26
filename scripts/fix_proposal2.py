with open("/mnt/c/veripen/docs/proposal_alignment.md", "r") as f:
    lines = f.readlines()

# Replace lines 55-77 (indices 54-76)
new_lines = [
    "## Status and Remaining Work (26 November 2026)\n",
    "\n",
    "Completed:\n",
    "\n",
    "- The formal Attacker–Verifier Separation model is documented.\n",
    "- The deterministic cells of the ablation are run (80 probes total) and the\n",
    "  primary and extension tables and figures are populated; the negative controls\n",
    "  ran at 100 probes per block.\n",
    "- The LLM cells (`llm_structured`, `llm_raw`) were executed with Gemini 3.1\n",
    "  Flash-Lite at temperature zero = 80 runs (40 per condition), 162 probes, 159\n",
    "  labelled true positives, zero false positives in every cell.\n",
    "- The S2-045 and Elasticsearch payload templates are validated end-to-end;\n",
    "  S2-057 is documented as a negative case on the pinned image.\n",
    "- The same-response verification baseline was executed on the 500-probe\n",
    "  corpus, including the LLM-judge cell with 401 valid verdicts (99 calls\n",
    "  errored on rate limits).\n",
    "- The determinism check re-evaluated each of the 1,000 benchmark responses\n",
    "  twenty times with every deterministic verifier (80,000 evaluations), zero\n",
    "  verdict flips. The LLM-judge determinism check was attempted but all judge\n",
    "  calls errored on provider rate limits.\n",
    "- The loop analysis was executed on struts2-s2057 with the LLM planner across\n",
    "  det_structured and det_raw conditions: 16 runs completed (10 det_structured,\n",
    "  6 det_raw), mean 3.94 steps per run (max 4), all 63 probes returned\n",
    "  CANARY_ECHO_ONLY except one CANARY_ABSENT.\n",
    "- The manuscript is written and compiles to `thesis/main.pdf` (50+ pages, zero\n",
    "  warnings, zero overfull boxes).\n",
    "\n",
    "Remaining optional items:\n",
    "\n",
    "- Rebuild S2-057 with the documented vulnerable configuration to convert it\n",
    "  from a negative extension case into a positive one.\n",
    "- Optional: target-side `execve` instrumentation for a ground truth stronger\n",
    "  than the marker file.\n",
    "- Optional: full response capture with a redaction policy for the artifact.\n",
    "- Optional: record Docker image digests next to the tags.\n",
]

# Replace lines 55-77 (indices 54-76)
new_lines = lines[:54] + new_lines + lines[77:]

with open("/mnt/c/veripen/docs/proposal_alignment.md", "w") as f:
    f.writelines(new_lines)
print("proposal_alignment.md FIXED")
