# VeriPen — Deterministic Exploit Verification for LLM-Based Autonomous Penetration Testing Agents

**Cross-Vector Attacker–Verifier Separation Framework**  
MSc Thesis — Department of Computer Science and Engineering  
Repository: https://github.com/anony-bocha/veripen

---

## 📁 Repository Structure (everything in this folder)

```
C:\veripen\
├── README.md                     # This file — full project overview
├── pyproject.toml                # Python package configuration
├── .env.example                  # Environment variable template
├── .gitignore
├── LICENSE
│
├── src\veripen\                  # Python framework source code
│   ├── __init__.py               # Package entry point (exports Canary, ExploitClaim, etc.)
│   ├── __main__.py               # CLI entry point
│   ├── cli.py                    # Command-line interface (run experiments, info, version)
│   ├── agents\                   # Agent Red (LLM planner) + heuristic baseline
│   │   ├── base.py               # BasePlanner interface
│   │   ├── llm.py                # LLMPlanner — generates ExploitClaim with {CMD} placeholder
│   │   └── heuristic.py          # HeuristicPlanner — rule-based baseline
│   ├── core\                     # Core infrastructure
│   │   ├── nonces.py             # Canary generation (S=X+Y), payload rendering, leak guard
│   │   ├── http.py               # HttpProbe — sends HTTP requests to targets
│   │   ├── config.py             # Settings (LLM model, API key, docker, timeouts)
│   │   ├── llm_rate.py           # Token estimation and rate limiting
│   │   ├── schemas.py            # Pydantic models (Canary, ExploitClaim, OracleResult, etc.)
│   │   └── errors.py             # Custom exceptions (CanaryLeakError, PlannerError, etc.)
│   ├── oracles\                  # Agent Blue — deterministic verification oracles
│   │   ├── base.py               # BaseVerifier, BaseOracle, GroundTruthChecker
│   │   ├── canary.py             # CanaryOracle — verifies arithmetic canary in response
│   │   ├── llm_judge.py          # LLMJudge — probabilistic baseline for comparison
│   │   └── router.py             # build_verifier — selects oracle by vulnerability type
│   ├── benchmarks\               # Experiment harness
│   │   ├── harness.py            # ExperimentRunner — orchestrates ablation runs
│   │   ├── runner.py             # DockerTargetRunner, TargetSession
│   │   ├── targets.py            # TARGETS registry (DVWA, Struts2, WebGoat, etc.)
│   │   ├── mock_target.py        # Mock vulnerable target for local testing
│   │   ├── reflection_trap.py    # Reflection trap target for soundness testing
│   │   └── metrics.py            # JSONL loading, aggregation, summarization
│   ├── analysis\                 # Statistical analysis
│   │   ├── stats.py              # GLMM, McNemar, condition summaries
│   │   └── plots.py              # Matplotlib plotting functions
│   └── utils\                    # Utility modules
│
├── scripts\                      # Automation and analysis scripts
│   ├── make_thesis_figures.py    # Generate thesis figures
│   ├── determinism_check.py      # Verify oracle determinism across repeats
│   ├── ablation_means.py         # Aggregate ablation results
│   ├── loop_analysis.py          # Degenerative loop analysis
│   ├── verification_baselines.py # Compare canary vs LLM-judge baselines
│   ├── negative_controls.py      # Negative control experiments
│   ├── evidence_dashboard.py     # Build examiner evidence dashboard
│   ├── build_thesis.sh           # Build LaTeX thesis
│   ├── render_thesis_pages.py    # Render thesis pages to images
│   └── ...
│
├── configs\                      # Experiment configurations
│   ├── demo.yaml                 # Demo configuration
│   └── experiments\              # Experiment config files
│
├── thesis\                       # LaTeX thesis source and compiled PDFs
│   ├── main.tex                  # Main thesis LaTeX source
│   ├── references.bib            # Bibliography
│   ├── main.pdf                  # Compiled thesis PDF (LaTeX)
│   ├── chapters\                 # Individual chapter .tex files
│   ├── appendices\               # Appendix .tex files
│   ├── figures\                  # All thesis figures (PNG)
│   │   ├── fig_architecture.png    # System block diagram (Agent Red / Blue / Target)
│   │   ├── fig_comparison.png      # VeriPen-X vs existing frameworks
│   │   ├── fig_ablation.png        # 4-condition ablation results
│   │   ├── fig_fp_bound.png        # False-positive bound vs nonce bit-length
│   │   └── fig_contributions.png   # Research contributions summary
│   └── ...
│
├── docs\                         # Documentation
│   ├── architecture.md           # System architecture document
│   ├── experiment_protocol.md    # Full experiment protocol
│   ├── proposal_extracted.txt    # Original proposal text
│   ├── proposal_consolidated.pdf # Consolidated thesis proposal PDF
│   ├── reproducibility.md        # Reproducibility guide
│   ├── threat_model.md           # Threat model
│   ├── llm_runbook.md            # LLM agent runbook
│   └── README.md
│
├── results\                      # Experiment results (pilot runs)
│   ├── ablation\                 # Ablation study results
│   ├── command-injection-pilot\  # Command injection pilot
│   ├── determinism\              # Determinism verification
│   ├── extension-targets\        # Extension target results
│   ├── llm-ablation-smoke\       # LLM ablation smoke tests
│   ├── loop-analysis\            # Loop analysis results
│   ├── negative_controls\        # Negative control results
│   └── verification-baselines\   # Verification baseline results
│
└── assets\                       # Additional assets (reserved)
```

---

## 🚀 Quick Start

### 1. Install the package
```powershell
cd C:\veripen
pip install -e .
```

### 2. Configure environment
```powershell
copy .env.example .env
# Edit .env and set your LLM_API_KEY and other settings
```

### 3. Run the framework
```powershell
# Check installation
python -m veripen --version

# List available targets
python -m veripen info

# Run a mock target experiment (no Docker required)
python -m veripen run --config configs\demo.yaml --target mock

# Run determinism check
python scripts\determinism_check.py

# Run verification baselines (canary vs LLM-judge)
python scripts\verification_baselines.py
```

### 4. Run the full ablation study

The full four-condition ablation requires Docker and LLM provider credentials:

```powershell
# Requires Docker for containerized targets
python -m veripen run --config configs\experiments\ablation.yaml --start-targets

# After the experiment has completed, calculate per-cell means:
python scripts\ablation_means.py

The ablation script executes runs; ablation_means.py processes existing summaries.
````

---

## 📊 What Has Been Run (Results Already Present)

The `results\` directory contains output from pilot experiments that were previously executed:

| Experiment | Status | Location |
|------------|--------|----------|
| Command injection pilot | ✅ Complete | `results\command-injection-pilot\` |
| Verification baselines | ✅ Complete | `results\verification-baselines\` |
| Ablation study | ✅ Complete | `results\ablation\` |
| Determinism check | ✅ Complete | `results\determinism\` |
| Negative controls | ✅ Complete | `results\negative_controls\` |
| Loop analysis | ✅ Complete | `results\loop-analysis\` |
| Extension targets | ✅ Complete | `results\extension-targets\` |
| LLM ablation smoke | ✅ Complete | `results\llm-ablation-smoke\` |

**Experimental Provenance and Limitations**

The `results/` directory contains timestamped experiment artifacts, including\
resolved configurations, probe records, run summaries, and derived metrics.\

These artifacts document previously executed experiments. Cloning the\
repository does not automatically reproduce those experiments. Reproduction\
requires the documented Python environment, Docker images, target fixtures,\
and any required LLM provider credentials.\

The analytical false-positive bound is conditional on the assumptions in\
`docs/threat_model.md`, particularly the assumption that a non-executing\
target's response is independent of the freshly generated canary sum.\

The adaptive `evaluate` control demonstrates an important limitation:\
a target that computes the arithmetic expression without executing the\
intended command can still return the expected sum.\

The primary quantitative analysis uses ThinkPHP and PHP-CGI. Struts2 and\
Elasticsearch are reported as extension studies, not as evidence of\
generalisation across all web vulnerability classes.\

---


---

## 🎯 Key Framework Components

### Agent Red (Generative Planner)
- `src\veripen\agents\llm.py` — LLM-based planner that emits `ExploitClaim` objects
- Uses `{CMD}` placeholder for arithmetic canary injection
- Structured JSON output with rationale

### Agent Blue (Deterministic Oracle)
- `src\veripen\oracles\canary.py` — CanaryOracle: pure function of response + canary
- No LLM, no sampling, no confidence scores
- Verdicts: VERIFIED / CANARY_ECHO_ONLY / CANARY_ABSENT / ERROR
- Rejection codes with recommended actions (BACKTRACK_BRANCH, MUTATE_ENCODING)

### Canary Invariant (S = X + Y)
- `src\veripen\core\nonces.py` — Generates 62-bit nonces, computes sum
- Sum never appears in the request (leak guard: `assert_no_canary_leak`)
- Expression is evaluated only by the target

### Ground-Truth Verification
- `src\veripen\oracles\base.py` — DockerFileGroundTruth reads marker file out-of-band
- Independent execution signal separate from the oracle

---

## 📄 Documents

| Document | Location | Description |
|----------|----------|-------------|
| Thesis Proposal | `docs\proposal_consolidated.pdf` | 16-page consolidated proposal |
| Full Thesis (FPDF) | `thesis\VeriPen_X_Full_Thesis.pdf` | 22-page full thesis |
| Full Thesis (LaTeX) | `thesis\main.pdf` | Compiled LaTeX thesis |
| Architecture | `docs\architecture.md` | System architecture |
| Experiment Protocol | `docs\experiment_protocol.md` | Full experiment methodology |
| Reproducibility | `docs\reproducibility.md` | How to reproduce results |

---

## 🔬 Research Contributions

1. **Formal Attacker–Verifier Separation** — State-transition model M = ⟨S, A, T, O⟩ with assumptions A1–A3
2. **Provable False-Positive Bound** — ε = L · 2⁻⁶¹ ≈ 4.34 × 10⁻¹³ for L = 10⁶ and N = 62 (Proposition 1). Both nonces are sampled independently from the upper half of the 62-bit range, so the triangular sum distribution peaks at 3·2⁶¹ − 1 with probability 2⁻⁶¹.
3. **In-Band Command Injection Scope** — PHP command injection (ThinkPHP, PHP-CGI) and Java OGNL/Groovy injection (Struts2, Elasticsearch). Out-of-band, blind, asynchronous, SQL injection, IDOR, XSS, and insecure deserialization are outside the demonstrated scope.
4. **Verifier–Planner Isolation** — Nested 4-condition ablation with structured telemetry
5. **Reproducible Artifacts** — Open-source implementation + benchmark dataset

---

## Experimental Provenance and Limitations

The `results/` directory contains timestamped experiment artifacts, including\
resolved configurations, probe records, run summaries, and derived metrics.

These artifacts document previously executed experiments. Cloning the\
repository does not automatically reproduce those experiments. Reproduction\
requires the documented Python environment, Docker images, target fixtures,\
and any required LLM provider credentials.

The analytical false-positive bound is conditional on the assumptions in\
`docs/threat_model.md`, particularly the assumption that a non-executing\
target's response is independent of the freshly generated canary sum.

The adaptive `evaluate` control demonstrates an important limitation:\
a target that computes the arithmetic expression without executing the\
intended command can still return the expected sum.

The primary quantitative analysis uses ThinkPHP and PHP-CGI. Struts2 and\
Elasticsearch are reported as extension studies, not as evidence of\
generalisation across all web vulnerability classes.

---

## 🛡️ Ethical Use

This framework is for **authorized security research only**:
- Test only on systems you own or have explicit written permission to test
- All experiments should run in isolated, containerized environments
- Do not target production systems, third-party infrastructure, or public networks
- Follow your institution's ethical guidelines and IRB requirements

---

## 📞 Support

- Framework issues: Check `src\veripen\cli.py` and `scripts\`
- Thesis writing: See `thesis\main.tex` and `docs\`
- Results analysis: See `scripts\analysis\` and `src\veripen\analysis\`