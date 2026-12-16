#!/usr/bin/env python3
"""Fix Proposition 1 section - replace lines 163-236 (0-indexed 162-235) with correct content"""

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

print(f"Total lines in file: {len(lines)}")

# Show current state around lines 162-236 (0-indexed)
print(f"Line 162 (index 162): {repr(lines[162])}")
print(f"Line 163 (index 163): {lines[163]}")
print(f"Line 164 (index 164): {lines[164]}")
print(f"...")
print(f"Line 228 (index 227): {lines[227]}")
print(f"Line 229 (index 228): {lines[228]}")
print(f"Line 230 (index 229): {lines[229]}")
print(f"Line 235 (index 235): {lines[235]}")
print(f"Line 236 (index 236): {lines[236]}")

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
maximum point probability $2^{-61}$ at $S=3\\cdot 2^{61}-1$.
"""

# Replace lines 162-235 (0-indexed) with new_block
new_lines = lines[:162] + [new_block] + lines[236:]

print(f"\\nOriginal lines: {len(lines)}, New lines: {len(new_lines)}")

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print("Done! Proposition 1 section FIXED successfully")
