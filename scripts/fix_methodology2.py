with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    c = f.read()

old1 = """Each nonce $X,Y$ is uniform over $\{0,\dots,2^N-1\}$, so $S=X+Y$ has a triangular
distribution on $\{0,\dots,2^{N+1}-2\}$. Its maximum point probability occurs at
$S=2^N$, where $\Pr(S=2^N)=2^{-N}$. By a union bound over positions, the
probability that $S$ appears accidentally at any one of $L$ positions is at most
$L \cdot 2^{-N}$."""

new1 = """Each nonce $X,Y$ is sampled independently and uniformly from the upper half of
the $N$-bit range:
\[
  X,Y \sim \operatorname{Uniform}\{2^{N-1},\ldots,2^N-1\}.
\]
Let $n=2^{N-1}$. The sum $S=X+Y$ has a triangular probability distribution
over $\{2^N, 2^N+1,\ldots,2^{N+1}-2\}$. For $k=0,\ldots,2n-2$:
\[
  \Pr(S=2^N+k)=
  \begin{cases}
    \dfrac{k+1}{n^2}, & 0\leq k<n,\\[6pt]
    \dfrac{2n-1-k}{n^2}, & n\leq k\leq 2n-2.
  \end{cases}
\]
The distribution reaches its maximum at the midpoint:
\[
  S_{\mathrm{mode}}=2^N+n-1=3\cdot 2^{N-1}-1,
\]
where its maximum point probability is
\[
  \max_s\Pr(S=s)=\frac{1}{n}=2^{-(N-1)}.
\]
For $N=62$, this maximum probability is $2^{-61}$.

Let $L$ denote an upper bound on the number of candidate digit positions in
the bounded response buffer scanned by the oracle. Under the non-executing
response-independence assumption, a union bound over these positions gives
\[
  \Pr(V\mid F)\;\leq\; L\cdot 2^{-(N-1)}.
\]
For $N=62$ and a conservative $L=10^6$:
\[
  \Pr(V\mid F)\;\leq\; 10^6\cdot 2^{-61}\;\approx\; 4.34\times10^{-13}.
\]
This is a conditional per-probe bound, not a family-wise guarantee. It depends
on the response-independence assumption A2 and does not protect against an
adaptive target that evaluates the arithmetic expression without executing the
injected command. The \texttt{evaluate} reflection trap in the implementation
is a concrete counterexample, and Chapter~\ref{ch:evaluation} reports it
separately rather than hiding it."""

if old1 in c:
    c = c.replace(old1, new1)
    print("Part 1 fixed")
else:
    print("Part 1 NOT FOUND")
    # Debug: find where the text differs
    import re
    # Find the section
    idx = c.find("Each nonce \\$X,Y\\$ is uniform")
    if idx >= 0:
        print(f"Found at position {idx}")
        print(repr(c[idx:idx+500]))

old2 = """The proposal's bound $(L-D_S+1)/(2^N-1)$ is a position-counting variant. The
union bound in \\cref{eq:soundness} is used here because it is easier to defend
and does not depend on overlap corrections. Because $S=X+Y$ is triangular rather
than uniform (both nonces are sampled from the upper half of the 62-bit range), using
$1/(2^N-1)$ would understate the maximum point probability ($2^{-N}$ rather than
$2^{-(N+1)}$); the bound above uses the correct maximum point probability
$2^{-61}$ at $S=2^N$."""

new2 = """The proposal's bound $(L-D_S+1)/(2^N-1)$ is a position-counting variant. The
union bound in \\cref{eq:soundness} is used here because it is easier to defend
and does not depend on overlap corrections. Because $S=X+Y$ is triangular
rather than uniform, using $1/(2^N-1)$ would understate the maximum point
probability ($2^{-N}$ rather than $2^{-(N-1)}$); the bound above uses the
correct maximum point probability $2^{-61}$ at $S=2^N+2^{N-1}-1$."""

if old2 in c:
    c = c.replace(old2, new2)
    with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
        f.write(c)
    print("Part 2 fixed - methodology.tex UPDATED")
else:
    print("Part 2 NOT FOUND")
