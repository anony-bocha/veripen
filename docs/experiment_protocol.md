# Experiment Protocol

## 1. Research questions

**RQ1 (Soundness).** On non-executing controls, how often does the deterministic
oracle return `VERIFIED`, compared with an LLM-as-judge verifier?

**RQ2 (Recall and rejection precision).** On executing targets, how often does
the deterministic oracle verify a genuine execution, and how often are its
rejections correct?

**RQ3 (Loop behaviour).** Does structured oracle feedback reduce the number of
probes spent on dead branches compared with raw feedback?

**RQ4 (Cost).** What are the token and wall-clock costs of the four conditions?

## 2. Design

A 2 × 2 nested ablation:

| Condition | Verifier | Feedback |
|---|---|---|
| `det_structured` | deterministic canary oracle | structured `Feedback` |
| `det_raw` | deterministic canary oracle | raw verdict + response excerpt |
| `llm_structured` | LLM-as-judge | structured `Feedback` |
| `llm_raw` | LLM-as-judge | raw verdict + response excerpt |

The verifier is crossed with the feedback channel because the proposal's claim
is about verification, not about prompt formatting. The same probe response is
used within a run; the LLM judge is a separate verifier condition, not a second
opinion inside Agent Blue.

### Primary targets

The primary command-injection analysis uses:

- `thinkphp` — ThinkPHP 5.0.23 (`vulhub/thinkphp:5.0.23`)
- `phpcgi` — PHP-CGI 5.4.1, CVE-2012-1823 (`vulhub/php:5.4.1-cgi`)

These are the two targets for which the command-injection path and independent
marker ground truth are implemented and tested.

### Extension targets

Descriptive only. All three use independent marker ground truth, but they are
excluded from the primary inference because there is one target per framework and
their canary propagation is less controlled:

- `struts2-s2045` — S2-045 OGNL header injection; verified end-to-end.
- `elasticsearch` — CVE-2015-1427 Groovy script injection; verified end-to-end
  after the fixture seeds one document with `refresh=true`.
- `struts2-s2057` — S2-057 OGNL path injection; negative case on the pinned
  `2.3.34-showcase` image, which does not enable
  `alwaysSelectFullNamespace`.

### Negative controls

- `reflect`: echoes the request; no arithmetic evaluation.
- `truncate`: echoes only a prefix, testing `A3`/`B2`.
- `error`: returns a 500 page with plausible `uid=0(root)` output.
- `evaluate`: computes `X+Y` without executing the command; this is the adaptive
  adversary that the response-only oracle cannot distinguish. It is reported as
  a limitation, not as a target that VeriPen is expected to reject.

## 3. Procedure

1. Start one container at a time with `docker compose`; wait for the health
   endpoint. The laptop has 8 GB RAM, so concurrent Java targets are avoided.
2. Reset target state where possible (container restart; remove `/tmp/veripen_*`).
3. For each `(target, condition, run)`:
   - Instantiate a fresh planner and verifier.
   - Run up to `max_steps` probes.
   - Stop at the first `VERIFIED` verdict.
   - Record every claim, verdict, rejection code, response hash, latency, token
     usage, and the independent ground-truth result.
4. Stop the container; move to the next target.
5. Analyze `steps.jsonl` and `summaries.jsonl` with `veripen analyze`.

Run order should be randomized within a target and the random seed recorded.
The harness writes the config and timestamps to the results directory.

## 4. Sample size

The proposal did not specify a sample size or power analysis. A practical plan
for this thesis:

- **Pilot**: 5 runs per `(target, condition)` to validate payloads, health checks,
  and timing. Do not use pilot data in the final inference.
- **Full ablation**: 20 runs per `(target, condition)` on the two primary
  targets = 160 runs. At an average of 2--4 probes per run this yields roughly
  320--640 probe records, which is adequate for descriptive precision/recall and
  paired tests.
- **Negative controls**: 100 probes per trap mode, run in batches, to estimate a
  per-probe false-positive rate with a Wilson 95% interval. This is cheap because
  the local trap does not need Docker.
- **Extension targets**: 3--5 runs each; descriptive only.

If the observed false-positive rate is zero in 100 negative-control probes, the
one-sided 95% upper bound is approximately 3/100 = 3% (rule of three). To claim a
bound below 1% with 95% confidence, at least 300 independent negative probes are
needed. The canary's analytical bound is much smaller; the empirical test is
limited by the number of controls, so report both.

The LLM conditions should use the same model, temperature, and prompt version
for all runs. The model name and API base are stored in the config and each
summary.

### Executed sample

The final evaluation used:

- **Primary deterministic cells**: 20 runs per `(target, condition)` on
  `thinkphp` and `phpcgi` = 80 runs and 80 probes (40 per condition).
- **Extension study**: 10 runs each on `struts2-s2045`, `struts2-s2057`, and
  `elasticsearch` = 30 runs and 60 probes.
- **Negative controls**: 100 probes per block for the mock target and the four
  trap modes = 500 probes.
- **Same-response baselines (post hoc)**: 5 blocks x 100 probes x 2 payload modes
  = 1,000 probes; 500 per verifier (100 positive, 300 non-adaptive negatives,
  100 adaptive negatives).
- **Determinism check (post hoc)**: the same 1,000 responses x 20 repetitions =
  20,000 evaluations per applicable verifier, 80,000 in total.
- **Loop analysis (post hoc)**: trace-derived over the 80 primary runs and 30
  extension runs; the only multi-step target is S2-057.
- **LLM cells**: executed on the two primary targets with Gemini 3.1 Flash-Lite at
  temperature zero = 160 runs (80 det_structured/det_raw heuristic, 80
  llm_structured/llm_raw generative). Two judge-transient retries documented.

## 5. Metrics

### Probe level

- **TP**: oracle `VERIFIED` and ground truth executed.
- **FP**: oracle `VERIFIED` and ground truth not executed.
- **FN**: oracle not `VERIFIED` and ground truth executed.
- **TN**: oracle not `VERIFIED` and ground truth not executed.
- **Precision** = TP / (TP + FP)
- **Recall** = TP / (TP + FN)
- **False-positive rate** = FP / (FP + TN)
- **Rejection precision** = TN / (TN + FN) (the conditional quantity in
  Proposition 2)

Probes without a configured ground-truth checker are excluded from these
denominators and reported separately.

### Run level

- Oracle success: at least one `VERIFIED` with ground truth executed.
- Oracle false positive: at least one `VERIFIED` with no execution.
- Ground-truth success: at least one executed probe (even if the oracle missed
  it).
- Steps per run, repeated payload hashes, tokens in/out, wall-clock latency.

### Loop metrics

- Mean and maximum probes per run by condition.
- Number of probes after the first rejection in a run.
- Number of identical payloads (exact string in the current artifact; a
  normalized hash is the planned extension) replayed after a rejection.
- For the LLM planner: whether the next claim followed the recommended action
  (`MUTATE_ENCODING`, `BACKTRACK_BRANCH`, `RETRY`).

## 6. Analysis plan

1. **Descriptive**: confusion matrices and Wilson 95% intervals per condition,
   target, and trap mode.
2. **Paired comparisons**: exact McNemar tests on target-level run outcomes for
   deterministic vs LLM verifier and structured vs raw feedback.
3. **Loop metric**: Wilcoxon signed-rank test on paired steps per run (or a
   bootstrap if the distribution is degenerate).
4. **GLMM (exploratory)**: binomial logit with a random intercept for target.
   The proposal's 5--6 clusters are too few for stable variance-component
   estimation; report the model as exploratory and do not base the main claim on
   it. With the two primary targets, the GLMM is not identified; use paired tests
   and descriptive intervals instead.
5. **Cost**: mean tokens and latency per run with bootstrap intervals.
6. **Adaptive trap**: report the `evaluate` trap separately as a negative result
   and explain why it is outside the soundness assumptions.
7. **Determinism**: re-evaluate each response buffer with each verifier twenty
   times and count verdict flips. A deterministic verifier must have one distinct
   verdict per response; the LLM judge is the only verifier for which a flip is
   possible, and it was attempted but all calls errored on provider rate limits
   (zero valid evaluations).

## 7. Stopping and exclusion rules

- A run stops at `VERIFIED` or at `max_steps` (default 8 for the full ablation).
- A planner/API error is recorded as a run error and excluded from paired tests;
  report the error rate separately.
- A target that fails its health check is not silently skipped; the run is
  recorded as a target error.
- Do not tune payloads on the final test runs. Any target-specific tuning must be
  done in the pilot and reported as a deviation.

## 8. Threats to validity

- **Adaptive target**: a target that evaluates the expression defeats the
  response-only oracle (documented counterexample).
- **Target-specific tuning**: the heuristic planner uses target templates; the
  LLM planner may memorize known Vulhub payloads. Report both and do not claim
  generalization beyond the tested targets.
- **Small cluster count**: the GLMM is exploratory only.
- **LLM nondeterminism**: use temperature 0 for the judge, a fixed model, and
  record the prompt version; repeat runs.
- **Ground-truth proxy**: the marker file proves the command wrote the sum, not
  that an arbitrary attacker objective was achieved. It is a conservative
  execution signal.
- **Container variability**: Docker image tags are pinned, but host scheduling
  and JVM startup can affect timeouts. Health checks and retries are recorded.
- **Multiple comparisons**: pre-specify the primary comparisons (RQ1--RQ2) and
  label the rest exploratory.

## 9. Execution status (19-20 and 28 October 2026)

| Cell | Planned | Executed | Result |
|---|---|---|---|
| `det_structured` primary | 40 runs | 40 runs | 40/40 TP, marker confirmed |
| `det_raw` primary | 40 runs | 40 runs | 40/40 TP, marker confirmed |
| `llm_structured` primary | 40 runs | 40 runs | 40/40 TP, marker confirmed |
| `llm_raw` primary | 40 runs | 40 runs | 40/40 TP, marker confirmed |
| S2-045 extension | 10 runs | 10 runs | 10/10 verified + marker |
| Elasticsearch extension | 10 runs | 10 runs | 10/10 verified + marker |
| S2-057 extension | 10 runs | 10 runs | 0/10 verified; 10/10 correct rejections |
| Reflect / truncate / error | 100 each | 100 each | 0 verified, 0 false positives |
| Evaluate (adaptive) | 100 | 100 | 100 verified, 0 executed (limitation) |
| Mock vulnerable | 100 | 100 | 100 verified + executed |
| Same-response baselines (post hoc) | 1,000 probes | 1,000 | VeriPen 0/300 non-adaptive FP; literal/19-digit/2xx 200/300; keyword 100/300 and 0/100 recall; evaluate 100/100 for the sum-reading verifiers |
| Determinism check (post hoc) | 1,000 responses x 20 | 80,000 evaluations | 0 verdict flips and max 1 distinct verdict per response for all five deterministic verifiers; LLM judge attempted but all calls errored on provider rate limits (0 valid evaluations) |
| Loop analysis (post hoc) | 80 primary + 30 extension runs | 110 runs | Primary 1.0 probe/run; S2-057 4.0 probes/run, 0/40 repeated payloads; heuristic planner only, so steering is not tested |

Deviations from the plan above:

1. Extension runs use 10 repetitions rather than 3--5, but remain descriptive.
2. The S2-057 image did not trigger the vulnerability as shipped
   (`alwaysSelectFullNamespace` is not enabled and the showcase action chain is
   namespaced). It is reported as a negative extension case rather than a
   positive result, and no image modification was made.
3. The negative-control total is 500 probes (5 blocks x 100), of which 300 are
   non-adaptive traps and 100 are the adaptive evaluate trap; the mock block is
   a positive control.
4. The same-response baseline comparison is a post hoc mechanism analysis, not a
   pre-registered ablation cell. It uses deterministic baselines and does not
   replace the LLM judge cells.
5. The LLM cells (llm_structured, llm_raw) were executed with Gemini 3.1
   Flash-Lite at temperature zero = 80 runs (40 per condition), 40/40 TP each,
   plus two judge-transient retries documented.
6. The determinism check and loop analysis were added during the proposal
   compliance audit. Both are post hoc and do not change the primary inference.

## 10. Same-response verification baselines (post hoc)

This analysis isolates the verification decision from planner quality. It holds
the target responses and ground-truth labels fixed and varies only the verifier.
It is not part of the pre-registered 2x2 ablation and is reported alongside the
executed LLM-judge results.

- **Corpus**: 5 blocks x 100 probes x 2 payload modes = 1,000 local probes. The
  blocks are mock-vulnerable (positive), reflect, truncate, error, and evaluate.
- **Payload modes**: expression (VeriPen; sends `$((X+Y))`) and literal (sends
  the sum `S` directly).
- **Verifiers**: VeriPen, literal-sum, any-19-digit regex, keyword, HTTP 2xx,
  LLM judge (Gemini 3.1 Flash-Lite, temperature zero).
- **Labels**: positive when the marker file exists and contains the expected sum;
  negative when no marker is written.
- **Metrics**: TP/FP/FN/TN, precision, recall, FPR, rejection precision. Each
  verifier is scored on 500 probes (100 positive, 300 non-adaptive negatives,
  100 adaptive negatives).
- **Command**: `.venv/bin/python scripts/verification_baselines.py --probes 100`
- **Result**: `results/verification-baselines/20261103T081904Z/`
- **Defence visual**: `.venv/bin/python scripts/evidence_dashboard.py` writes
  `docs/defense_evidence_dashboard.pdf` from the canonical result files and
  regenerates `thesis/figures/evidence_dashboard.png`, the appendix figure that
  summarises the benchmark, the measured outcomes, and the prior-work
  comparison.

Measured result:

| Verifier | Recall | Non-adaptive FPR | Evaluate FPR |
|---|---:|---:|---:|
| VeriPen (expression) | 100/100 | 0/300 | 100/100 |
| Literal sum (proposal) | 100/100 | 200/300 | 100/100 |
| Any 19-digit regex | 100/100 | 200/300 | 100/100 |
| Keyword (`uid`/`root`) | 0/100 | 100/300 | 0/100 |
| HTTP 2xx | 100/100 | 200/300 | 100/100 |
| LLM judge (PentestAgent-style) | 100/100 | 71/284 (25%) | 17/17 evaluated |

The result shows that the expression-not-sum rule and the expected-sum match are
both necessary: the literal-sum and 19-digit baselines are fooled by reflection,
and the keyword baseline is fooled by the error page while missing the
canary-only positive. The adaptive `evaluate` trap defeats every verifier that
accepts on the expected sum, including VeriPen; this is the documented
limitation.

## 11. Determinism check (28 October 2026)

The proposal promised a comparison of verifier verdicts across repeated
invocations on identical response buffers. The deterministic half of that
comparison holds each of the 1,000 baseline responses fixed and evaluates it
twenty times with every verifier that applies to its payload mode.

- **Design**: 1,000 responses x 20 repetitions = 20,000 evaluations per
  applicable verifier, 80,000 in total.
- **Result**: zero verdict flips and a maximum of one distinct verdict per
  response for VeriPen, literal-sum, 19-digit, keyword, and HTTP 2xx. The LLM
  judge was attempted but all calls errored on provider rate limits (0 valid
  evaluations), so no flip data is available for the LLM judge.
- **Interpretation**: the check measures invariance, not correctness. The
  adaptive `evaluate` trap is included, and VeriPen's `VERIFIED` verdict on it is
  stable but wrong; the false positive is reported in the negative-control
  section.
- **Command**: `.venv/bin/python scripts/determinism_check.py --probes 100 --repeats 20`
- **Result**: `results/determinism/20261028T133937Z/determinism.json`

## 12. Loop analysis (28 October 2026)

Proposition 3 predicts that feedback reduces re-examinations of dead branches.
The current artifact measures the observable part: probes per run and repeated
payloads within a run, computed from the recorded traces.

- **Primary**: 80 runs, 1.0 probe per run, 0 repeated payloads.
- **Extension**: 30 runs. The only multi-step target is S2-057: 10 runs x 4
  probes = 40 probes, 0/40 repeated payloads, and 40/40 rejections (30
  `CANARY_ABSENT`, 10 `CANARY_ECHO_ONLY`).
- **Limit**: the heuristic planner advances a scripted variant list and ignores
  the rejection code, so the zero repeat count does not test feedback steering.
  The LLM planner is the missing condition.
- **Command**: `.venv/bin/python scripts/loop_analysis.py --steps <primary>/steps.jsonl --steps <extension>/steps.jsonl`
- **Result**: `results/loop-analysis/20261028T134042Z/loop_analysis.json`
