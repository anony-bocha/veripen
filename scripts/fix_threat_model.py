#!/usr/bin/env python3
# Fix threat_model.md - correct the probability bound

with open("/mnt/c/veripen/docs/threat_model.md", "r") as f:
    c = f.read()

old_block = """## 3. Soundness (re-derived)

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
Pr(V | F) ≤ 10^6 · 2^-61 ≈ 4.34 × 10^-13.
```

This is a per-probe bound, not a family-wise bound. The thesis reports it as a
conditional guarantee; it does not claim robustness against a target that
evaluates the arithmetic expression without executing the command.

The proposal's expression `(L - D_S + 1)/(2^N - 1)` is a position-counting
variant of the same idea. The implementation uses the union bound above because
it is easier to defend and does not rely on a particular overlap correction."""

new_block = """Each nonce $X,Y$ is sampled independently and uniformly from the upper half of
the $N$-bit range:
\\[
  X,Y \\sim \\operatorname{Uniform}\\{2^{N-1}, 2^{N-1}+1, \\ldots, 2^N-1\\}.
\\]
The sum $S = X + Y$ therefore has support
\\[
  S \\in \\{2^N, 2^N+1, \\ldots, 2^{N+1}-2\\}
\\]
with $N=62$ bits per nonce giving $2^{62}$ possible values per nonce and
$2^{122}$ possible nonce pairs.

Because both nonces are sampled from the same upper-half range, the sum $S$ has a
triangular distribution. Its maximum probability occurs at the midpoint of the
support:
\\[
  S_\\mathrm{mode} = 2^N + 2^{N-1} - 1 = 3\\cdot 2^{N-1} - 1,
\\]
with
\\[
  \\max_s \\Pr(S=s) = \\frac{1}{2^{N-1}} = 2^{-(N-1)}.
\\]

A union bound over at most $L$ candidate digit positions in the response buffer
therefore gives the per-probe false-positive bound:
\\[
  \\Pr(V \\mid F) \\;\le\\; L \\cdot 2^{-(N-1)}.
\\]

For $N=62$ and a conservative $L = 10^6$ bytes:
\\[
  \\Pr(V \\mid F) \\;\le\\; 10^6 \\cdot 2^{-61} \\;\\approx\\; 4.34\\times10^{-13}.
\\]
This is a per-probe bound, not a family-wise bound. It is conditional on
Assumption~\\ref{ass:a2}: a target that evaluates the arithmetic expression
without executing the command violates the assumption and can defeat the oracle.
The \\texttt{evaluate} reflection trap in the implementation is a concrete
counterexample, and Chapter~\\ref{ch:evaluation} reports it separately rather than
hiding it.

The proposal's bound $(L-D_S+1)/(2^N-1)$ is a position-counting variant. The
union bound in \\cref{eq:soundness} is used here because it is easier to defend
and does not depend on overlap corrections. Because $S=X+Y$ follows a triangular
rather than uniform distribution (both nonces are sampled from the upper half of
the $62$-bit range), using $1/(2^N-1)$ would understate the maximum point
probability ($2^{-62}$ rather than $2^{-61}$); the bound above uses the correct
maximum point probability $2^{-61}$ at $S=3\\cdot 2^{61}-1$."""

if old_block in c:
    c = c.replace(old_block, new_block)
    with open("/mnt/c/veripen/docs/threat_model.md", "w") as f:
        f.write(c)
    print("threat_model.md FIXED")
else:
    print("ERROR: Old block not found in threat_model.md")
    # Print lines around 82-102 for debugging
    lines = c.split("\\n")
    for i, line in enumerate(lines):
        if i >= 79 and i <= 110:
            print(f"{i+1}: {line}")
