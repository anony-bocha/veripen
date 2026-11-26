# Threat Model, Assumptions, and Formal Notes

This document replaces the under-specified assumption list in the proposal with
an explicit model that matches the implementation. It is the reference for the
thesis's formal chapter.

## 1. Entities

- **Planner (Agent Red)**: an LLM or heuristic that emits `ExploitClaim`
  objects. It may be wrong, inconsistent, or adversarial. It does not see the
  canary or the ground-truth label.
- **Oracle (Agent Blue)**: a deterministic program that generates the canary,
  sends the probe, and classifies the response. It has no LLM in its decision
  path.
- **Target**: a containerized vulnerable application, a local mock, or a
  reflection trap. It may be honest (executes the command), reflective (echoes
  the request), error-prone (returns 500 pages), or adaptive (evaluates
  arithmetic without executing a command).
- **Harness**: starts targets, records probes, and checks independent ground
  truth. It is trusted for evaluation but not part of the oracle's decision.

## 2. Assumptions

### A1 — Synchronous in-band execution

The vulnerable sink executes the injected command/expression synchronously and
returns its output in the same HTTP response that the oracle reads. Out-of-band,
blind, asynchronous, and client-side sinks are out of scope.

### A2 — Non-executing response independence

A non-executing target's response does not contain the canary sum `S` unless it
can derive `S` from the request. In particular, simple reflection echoes the
request payload (which contains the expression, not `S`), and generic error pages
do not contain arbitrary 19-digit numbers equal to `S`.

This is the load-bearing assumption. A target that evaluates `X+Y` but does not
execute the injected command violates A2 and can defeat the oracle. The
`evaluate` reflection trap is a concrete counterexample; it is reported as an
adaptive-adversary limitation, not hidden.

### A3 — Observable, bounded response

The response — headers and body — is available to the oracle before any
truncation of the canary position, and its encoding preserves ASCII digits. The
oracle scans response headers as well as the body because some sinks (e.g., the
S2-057 URL-path OGNL case) place the result in a `Location` header. Header and
URL-path probes use the `curl` backend so that a committed-but-unclosed chunked
response still yields the captured bytes. If a transport or proxy drops the
response before the sum, the oracle may return `CANARY_ABSENT` (a false
negative), not `VERIFIED`.

### A3′ — No canary leakage

The rendered request contains neither `S` nor an encoding of `S`. The
implementation enforces this at runtime (`assert_no_canary_leak`). The oracle's
nonces and the expected sum are generated after the planner's payload is fixed
and are never returned to the planner.

### B1 — Canary syntax validity

The substituted expression is syntactically valid in the sink's language:
`$((X+Y))` for POSIX shell, `(X+Y)` inside PHP/OGNL/Groovy, and the target-specific
wrapping required by the framework.

### B2 — Output preservation

The target's output pipeline preserves the decimal digits of the sum (e.g., it
does not reformat the number, truncate the output before it, or transform it
into a non-text encoding). HTML escaping of digits is harmless; arithmetic
reformatting with separators would break the scan.

### B3 — Ground-truth marker

For targets with an independent checker, the command writes `S` to a fresh
marker path that the harness can read. The marker path is unpredictable and is
not part of `S`. Targets without this property are evaluated descriptively and
excluded from precision/recall claims.

## 3. Soundness (re-derived)

Let:

- `S` be a uniformly sampled value from a support of size `M = 2^N - 1`
  (for `N=62`, `S ∈ [2^62, 2^63-2]`, which fits signed 64-bit arithmetic).
- `L` be the maximum number of candidate digit positions in the response.
- `F` be the event that the target did not execute the command.
- `V` be the event that the oracle returns `VERIFIED`.

Under A1–A3′, and assuming the non-executing response is independent of `S`
(A2), the probability that a fixed 19-digit string `S` appears accidentally is
at most `L / M` (union bound over positions). Therefore:

```
Pr(V | F) ≤ L / (2^N - 1).
```

For `N=62` and a conservative `L = 10^6` bytes:

```
Pr(V | F) ≤ 10^6 / (2^62 - 1) ≈ 2.2 × 10^-13.
```

This is a per-probe bound, not a family-wise bound. The thesis reports it as a
conditional guarantee; it does not claim robustness against a target that
evaluates the arithmetic expression without executing the command.

The proposal's expression `(L - D_S + 1)/(2^N - 1)` is a position-counting
variant of the same idea. The implementation uses the union bound above because
it is easier to defend and does not rely on a particular overlap correction.

## 4. Recall and rejection precision

Let:

- `δ_trunc` be the probability that a genuinely executing target's output is
  truncated or transformed before the oracle sees it.
- `p` be the prior probability of execution for a probe.
- `ε` be the soundness bound above.

Assuming the oracle verifies all non-truncated executions (A1, B1, B2):

```
Recall = Pr(V | Executed) ≥ 1 - δ_trunc.
```

For a rejection `R` (not `VERIFIED`), Bayes' rule gives:

```
Pr(¬Executed | R) = (1-ε)(1-p) / ((1-ε)(1-p) + p·δ_trunc).
```

This is the conditional rejection precision. It degrades when truncation is
common or when executions are rare. The thesis reports the empirical version
from labelled probes, not only the formula.

## 5. Loop elimination

Let `T_absent` be the number of steps a planner would spend on a dead branch if
it received no useful negative signal, and let `ρ` be the probability that the
planner follows the oracle's `BACKTRACK_BRANCH`/`MUTATE_ENCODING` guidance. Then
the expected number of degenerative re-examinations is:

```
E[|L_deg|] = (1 - ρ) · T_absent.
```

This is a behavioural proposition, not a property of the oracle alone. The
harness measures `steps per run`, repeated payload hashes, and the number of
probes after the first `CANARY_ECHO_ONLY`/`CANARY_ABSENT`. The LLM planner's
steering compliance is an empirical quantity.

## 6. Adaptive adversaries

A target can defeat a response-only canary oracle by:

1. Parsing `$((X+Y))` or `(X+Y)` from the request.
2. Computing `X+Y`.
3. Returning the sum without executing the injected command.

The `evaluate` reflection trap implements exactly this attack. The oracle cannot
distinguish it from execution using the response alone. Mitigations that are out
of scope for this thesis include a second, differently encoded canary, a
side-effect check integrated into the oracle, or a target-side instrumentation
channel. The thesis reports the limitation and recommends defense-in-depth.

## 7. What the oracle does not claim

- It does not prove that a vulnerability is exploitable in production.
- It does not verify out-of-band, blind, or asynchronous effects.
- It does not verify non-computational flaws (IDOR, BOLA, XSS).
- It does not prove that the planner's payload is the only way to trigger the
  sink.
- It does not protect against a compromised harness or a malicious Docker
  runtime.
