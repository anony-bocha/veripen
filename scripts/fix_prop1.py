#!/usr/bin/env python3
# Fix all remaining thesis issues

import re

# Fix Chapter 3 methodology.tex - Proposition 1 section
with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    c = f.read()

# Find the Proposition 1 section and clean up duplicates
# Find where "Each nonce" starts
start_idx = c.find("Each nonce $X,Y$ is sampled independently")
end_idx = c.find("\\section{Recall and Rejection Precision}", start_idx)

if start_idx == -1 or end_idx == -1:
    print(f"start_idx={start_idx}, end_idx={end_idx}")
else:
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
"""

    c = c[:start_idx] + new_block + c[end_idx:]
    with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
        f.write(c)
    print("Proposition 1 section fixed")

print("Done with methodology fix")