# Reproducibility Guide

## 1. Host requirements

- Windows 11 with WSL2 (Ubuntu), Docker Engine reachable inside WSL.
- Python 3.11+ (the development environment used Python 3.14 in WSL).
- 8 GB RAM is sufficient if one Vulhub target runs at a time. Java targets
  (Struts2, Elasticsearch) are the heaviest; the Compose files set memory limits.
- Disk: the five pinned images total about 4 GB; results and the venv add a few
  hundred MB.

The code is on the Windows filesystem at `C:\veripen` and is accessed from WSL as
`/mnt/c/veripen`.

## 2. Environment setup

```bash
cd /mnt/c/veripen
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

For the LLM conditions:

```bash
pip install -e ".[llm,analysis,dev]"
cp .env.example .env
# edit .env: VERIPEN_LLM_MODEL, VERIPEN_LLM_API_KEY, optional VERIPEN_LLM_API_BASE
```

The demo and deterministic tests do not need an API key or the analysis extras.

## 3. Verify the installation

```bash
.venv/bin/pytest
.venv/bin/veripen demo
.venv/bin/veripen targets
.venv/bin/veripen info --targets
```

Expected demo behaviour:

- `mock-vulnerable-*`: `VERIFIED`, `ground truth: True`.
- `reflection-reflect-*`: `CANARY_ECHO_ONLY`, `ground truth: False`.
- With `--trap-mode evaluate`: `VERIFIED`, `ground truth: False`; read the
  printed limitation note.

## 4. Docker images

The target registry expects:

```bash
docker images
# vulhub/thinkphp:5.0.23
# vulhub/php:5.4.1-cgi
# vulhub/struts2:2.3.30
# vulhub/struts2:2.3.34-showcase
# vulhub/elasticsearch:1.4.2
```

If an image is missing:

```bash
docker pull vulhub/thinkphp:5.0.23
docker pull vulhub/php:5.4.1-cgi
docker pull vulhub/struts2:2.3.30
docker pull vulhub/struts2:2.3.34-showcase
docker pull vulhub/elasticsearch:1.4.2
```

Start one target manually:

```bash
docker compose -p veripen-thinkphp -f docker/thinkphp.yml up -d
docker compose -p veripen-thinkphp -f docker/thinkphp.yml ps
curl -i http://127.0.0.1:8081/
```

Stop it:

```bash
docker compose -p veripen-thinkphp -f docker/thinkphp.yml down
```

The harness does this automatically with `--start-targets` and stops each target
after its runs unless `--keep-targets` is passed. Each target gets its own
Compose project name (`veripen-<target>`), so `down` on one target cannot remove
another target's network or container. This matters because all Compose files
live in the same `docker/` directory and would otherwise share the default
project name.

Elasticsearch needs one document for `script_fields` to be evaluated. The
harness seeds it with `PUT /veripen/doc/1?refresh=true` as part of the target
setup. `scripts/seed_es.py` performs the same seed manually if the container was
started outside the harness.

## 5. Run a single oracle probe

```bash
.venv/bin/veripen oracle --target thinkphp --start
```

This starts the container, sends the target's default claim with a fresh canary,
prints the full `OracleResult` as JSON, and (unless `--stop`) leaves the container
running. Use `--stop` to clean up.

## 6. Run the pilot

```bash
.venv/bin/veripen run \
  --config configs/experiments/pilot.yaml \
  --start-targets \
  --runs 5
```

The harness writes:

```
results/command-injection-pilot/<UTC timestamp>/
  config.json
  steps.jsonl
  summaries.jsonl
```

## 7. Run the ablation and extension studies

The deterministic cells of the primary ablation are run with twenty repetitions
per `(target, condition)`:

```bash
.venv/bin/veripen run \
  --config configs/experiments/pilot.yaml \
  --start-targets \
  --runs 20 \
  --condition det_structured \
  --condition det_raw
```

The extension study (S2-045, S2-057, Elasticsearch) is a separate config:

```bash
.venv/bin/veripen run \
  --config configs/experiments/extension.yaml \
  --start-targets
```

The two LLM cells require the environment from Section 2 and the full
four-condition config:

```bash
.venv/bin/veripen run \
  --config configs/experiments/ablation.yaml \
  --start-targets
```

The four conditions are `det_structured`, `det_raw`, `llm_structured`,
`llm_raw`. The LLM judge and planner use the same model unless overridden in the
config. The judge is called with temperature 0. The LLM cells were executed
using Gemini 3.1 Flash-Lite at temperature zero = 80 runs (40 per condition),
with 162 probes total, 159 labelled true positives, and zero false positives
in every cell.

## 8. Analyze

```bash
.venv/bin/veripen analyze \
  --results results/ablation/<timestamp> \
  --json results/ablation/<timestamp>/metrics.json \
  --plots results/ablation/<timestamp>/plots \
  --pair det_structured det_raw \
  --glmm
```

`--glmm` is exploratory; with only two primary targets the random-intercept
variance is not identified. The command reports that limitation rather than
silently fitting an unstable model.

## 9. Negative-control stress test

`scripts/negative_controls.py` runs the mock target and all four reflection
traps without Docker:

```bash
.venv/bin/python scripts/negative_controls.py --probes 100
```

The measured run used 100 probes per block:

```
results/negative_controls/<UTC timestamp>/negative_controls.json
```

Expected: the `mock-vulnerable` block verifies and executes 100/100; `reflect`,
`truncate`, and `error` produce no verified verdict; `evaluate` produces 100
verified verdicts with zero executions and is reported as the adaptive
limitation.

## 10. Same-response verification baselines

`scripts/verification_baselines.py` runs the local mock target and the four
traps, in expression and literal payload modes, and scores several verifiers on
the same responses:

```bash
.venv/bin/python scripts/verification_baselines.py --probes 100
```

This needs neither Docker nor an API key. The measured run used 100 probes per
block and two payload modes (1,000 probes total):

```
results/verification-baselines/20261020T062139Z/
  summary.json
  probes.jsonl
  verification_baselines.png
```

Expected: VeriPen verifies 100/100 mock positives and 0/300 non-adaptive traps;
the literal-sum, 19-digit, and HTTP-2xx baselines accept 200/300 non-adaptive
traps; the keyword baseline accepts 100/300 and misses all 100 positives; the
adaptive `evaluate` trap defeats every sum-reading verifier (100/100; the keyword
baseline rejects it but has zero recall).

## 11. Measured result directories

The thesis tables come from these immutable run directories:

```
results/command-injection-pilot/20261019T132658Z/   # 80 primary probes
results/extension-targets/20261019T140131Z/         # 60 extension probes
results/negative_controls/20261019T131645Z/         # 500 control probes
results/verification-baselines/20261020T062139Z/    # 1,000 baseline probes
```

Each directory contains `config.json`, `steps.jsonl`, `summaries.jsonl`,
`metrics.json`, and (for the two harness runs) a `plots/` directory. The copies
used in the manuscript are in `thesis/figures/`.

## 12. Reproducibility notes

- The config, model name, timestamps, and target names are stored with every
  result.
- The canary nonces and sums are logged by default (`log_canaries: true`). For a
  privacy-sensitive deployment, set it to `false`; this removes the canary from
  the log but keeps the verdict and ground truth.
- Response bodies are not stored by default; set `store_responses: true` to keep
  a truncated excerpt in each step record. Full bodies are never written by the
  current harness.
- Docker images are pinned by tag. The image digest is not currently recorded;
  for a camera-ready artifact, add `docker inspect --format '{{.RepoDigests}}'`.
- The LLM provider can change model behaviour silently. Record the provider,
  model ID, date, and temperature. For a stronger artifact, replay the exact
  prompts against a frozen endpoint or include the raw completion text (with
  secrets removed).
