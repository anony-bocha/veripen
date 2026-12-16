#!/usr/bin/env python3
# Fix Proposition 1 in methodology.tex

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find start and end of Proposition 1 section
start_idx = None
end_idx = None

for i, line in enumerate(lines):
    if "Each nonce \\$X,Y\\$ is sampled independently" in line:
        start_idx = i
    if start_idx is not None and "The proposal's bound" in line and i > start_idx:
        end_idx = i
        break

print(f"start_idx = {start_idx} (line {start_idx + 1})")
print(f"end_idx = {end_idx} (line {end_idx + 1})")

if start_idx is None or end_idx is None:
    print("ERROR: Could not find start/end of Proposition 1 section")
    exit(1)

# New content for Proposition 1
new_block = """Each nonce $X,Y$ is sampled independently and uniformly from the upper half of
the $N$-bit range:
\\[  X,Y \\sim \\operatorname{Uniform}\\{2^{N-1}, 2^{N-1}+1, \\ldots, 2^N-1\\}.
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

# Replace lines start_idx through end_idx
new_lines = lines[:start_idx] + [new_block] + lines[end_idx:]

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print("Proposition 1 fixed successfully!")
print(f"Original: {len(lines)} lines, New: {len(new_lines)} lines")
