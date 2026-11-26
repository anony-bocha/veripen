# VeriPen Architecture

## 1. Design goal

VeriPen separates two questions that existing agents conflate:

1. **What should we try next?** This is a generative search problem. Agent Red
   may use an LLM, a heuristic, or a human.
2. **Did the attempt actually execute?** This is an evidence problem. Agent Blue
   must answer it with a deterministic function of the response buffer and a
   freshly generated canary.

The separation is not cosmetic. It means the verifier can be tested against a
fixed response buffer, the planner can be swapped without changing the oracle,
and the oracle's false-positive behaviour can be analysed independently of the
planner's skill.

## 2. Components

| Component | Module | Responsibility |
|---|---|---|
| Claim schema | `core/schemas.py` | `ExploitClaim`, `TargetSpec`, `Canary`, `OracleResult`, `Feedback` |
| Canary engine | `core/nonces.py` | CSPRNG nonces, arithmetic expression, rendering, leak guard |
| HTTP probe | `core/http.py` | POST/raw body, query, header, JSON, URL-path dispatch; `curl` backend for header and URL-path probes |
| Deterministic oracle | `oracles/canary.py` | Generate canary, prepare payload, send probe, scan response, classify verdict |
| Ground-truth checker | `oracles/base.py` + `benchmarks/harness.py` | Independently inspect the target-side marker after the verifier decision |
| LLM judge baseline | `oracles/llm_judge.py` | Same probe, LLM verdict, for the ablation |
| Heuristic planner | `agents/heuristic.py` | Offline baseline and test fixture |
| LLM planner | `agents/llm.py` | Agent Red via `litellm` |
| Target registry | `benchmarks/targets.py` | Pinned Vulhub targets, local mock, reflection traps |
| Container runner | `benchmarks/runner.py` | One-at-a-time Compose lifecycle (per-target project names), HTTP fixture seeding, health checks |
| Harness | `benchmarks/harness.py` | Runs, feedback modes, JSONL, summaries |
| Metrics | `benchmarks/metrics.py` | Confusion matrices, precision/recall, loop and cost metrics |
| Statistics | `analysis/stats.py` | McNemar, Wilcoxon, Wilson intervals, exploratory GLMM |
| CLI | `cli.py` | `demo`, `oracle`, `run`, `analyze`, `targets`, `trap`, `mock` |

## 3. Data flow

```
TargetSpec ──> Planner ──> ExploitClaim(candidate_payload contains {CMD})
                                   │
                                   ▼
                    CanaryOracle.prepare()
                    - generate X, Y, S = X + Y
                    - render expression E(X,Y), not S
                    - assert S not in payload
                                   │
                                   ▼
                    HttpProbe.send()  ──> target
                                   │
                                   ▼
                    response buffer r
                                   │
                 ┌─────────────────┴─────────────────┐
                 ▼                                   ▼
       canary scan: S in headers or body?                ground truth: marker file
                 │                           (independent, harness only)
                 ▼
       VERIFIED / ECHO_ONLY / ABSENT
                 │
                 ▼
       Feedback (no ground truth) ──> planner update
```

The ground-truth check runs after the oracle decision and is stored in the JSONL
record. It is never included in `Feedback`; the planner cannot use the label to
"learn" whether it succeeded outside the oracle's verdict.

## 4. Canary protocol

For `N = 62`:

- `X`, `Y` are sampled uniformly from `[2^61, 2^62 - 1]`.
- `S = X + Y` lies in `[2^62, 2^63 - 2]`; every value has exactly 19 decimal
  digits, and the sum fits in signed 64-bit arithmetic (which POSIX shells, PHP,
  OGNL, and Groovy use in the target images).
- The request contains `$((X+Y))` (shell), `(X+Y)` (PHP/OGNL/Groovy), or the
  language-appropriate equivalent. It never contains `S`.
- The oracle scans for the decimal string of `S`. If the target reflects the
  request, it reflects the expression, not the sum. If the target executes the
  expression, it returns the sum.
- A marker path `/tmp/veripen_<random>` is embedded in the command for the
  independent ground-truth check. The path contains no part of `S`.

`assert_no_canary_leak` raises `CanaryLeakError` if any rendered payload contains
the sum. This guards against a misconfigured template that would make reflection
indistinguishable from execution.

### Why the expression, not the sum?

If the oracle substituted the literal `S` into the payload, a target that simply
echoes the request would echo `S`, and the oracle would falsely verify it. The
proposal's wording ("substitute S into {CMD}") is ambiguous on this point; the
implementation resolves it by substituting an *expression that computes S*. The
resulting soundness argument is different and is stated explicitly in
`docs/threat_model.md`.

## 5. Verdict semantics

| Verdict | Meaning | Recommended action |
|---|---|---|
| `VERIFIED` | The computed canary appears in the response. | `STOP` |
| `CANARY_ECHO_ONLY` | Payload tokens appear, but the sum does not. | `MUTATE_ENCODING` |
| `CANARY_ABSENT` | Neither the sum nor a recognizable echo marker appears. | `BACKTRACK_BRANCH` |
| `ERROR` | The probe failed before a verdict (timeout, connection, oracle error). | `RETRY` |

The verdict is a pure function of `(response_buffer, expected_canary)`. There is
no confidence score and no sampling in the decision path.

## 6. Injection-point dispatch

| Injection point | Request shape |
|---|---|
| `POST_BODY` | form field `parameter_name=payload` |
| `RAW_BODY` | raw body as supplied (ThinkPHP, PHP-CGI, Elasticsearch) |
| `QUERY_PARAM` | `?parameter_name=payload` |
| `HTTP_HEADER` | `parameter_name: payload` |
| `JSON_FIELD` | `{"parameter_name": payload}` (dotted paths supported) |
| `URL_PATH` | target URL + payload (S2-057 template supplies its own escaping) |

Target-specific encoding is controlled by `TargetSpec.encode_command`. The
ThinkPHP target URL-encodes the canary expression and marker path inside the
`get[]` form value. `HTTP_HEADER` and `URL_PATH` probes use the `curl` backend
when it is available because framework error handlers can truncate a chunked
response after committing the canary; `httpx` remains the control backend.
Because some sinks return the result in a `Location` header, the oracle scans
response headers as well as the body.

## 7. Feedback modes

The ablation crosses verifier type with feedback channel:

- **Structured**: the planner receives `Feedback` (status, rejection code,
  recommended action, short message, latency, canary digit count). It does not
  receive the raw response or the ground-truth label.
- **Raw**: the planner receives the verdict plus a truncated response excerpt
  and the oracle's short observation. It still does not receive the ground truth.

The deterministic oracle is identical in both modes; only the planner's
observation changes.

## 8. Ground truth

For command-injection targets, the canary command writes `S` to a fresh marker
path and cats it. The harness checks the marker out-of-band:

- Docker target: `docker exec <container> sh -c 'cat <path>'`.
- Local mock: read the path from the WSL filesystem.
- No checker: `ground_truth = null`; the probe is excluded from precision/recall.

This gives an independent execution signal that does not depend on the oracle's
response scan. It also exposes the difference between "the oracle verified" and
"the command actually ran" when a target is adaptive (see the `evaluate` trap).

## 9. Artifact format

`steps.jsonl` (one record per probe):

```json
{
  "run_id": "...",
  "target": "thinkphp",
  "condition": "det_structured",
  "step": 0,
  "claim": {"candidate_payload": "... {CMD} ...", "...": "..."},
  "result": {
    "verdict": "VERIFIED",
    "rejection_code": null,
    "recommended_action": "STOP",
    "canary": {"nonce_x": 0, "nonce_y": 0, "sum": 0, "digits": 19},
    "response_hash": "...",
    "ground_truth": true,
    "latency_ms": 123.4
  },
  "feedback": {"status": "VERIFIED", "recommended_action": "STOP"},
  "tokens_in": 0,
  "tokens_out": 0
}
```

`summaries.jsonl` contains one record per run with counts, oracle/ground-truth
success flags, false-positive count, token totals, and duration.

## 10. Failure handling

- A planner error ends the run with `summary.error`; the experiment continues.
- A verifier timeout returns `ERROR` and is counted separately from a rejection.
- A target container failure is recorded as a target-level summary error.
- Docker is optional for the offline demo and tests.
