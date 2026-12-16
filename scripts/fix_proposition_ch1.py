#!/usr/bin/env python3
# Fix all remaining issues in thesis

import os
base = "/mnt/c/veripen/thesis/chapters/01_introduction.tex"
with open(base, "r") as f:
    c = f.read()

# Fix Chapter 1 contribution map: old bound 10^6/(2^62-1) ≈ 2.2×10^-13 → new bound 10^6·2^-61 ≈ 4.34×10^-13
old = r"$10^{6}/(2^{62}-1)\approx2.2\times10^{-13}$"
new = r"$10^{6}\cdot 2^{-61}\approx4.34\times10^{-13}$"
if old in c:
    c = c.replace(old, new)
    print("Fixed Chapter 1 contribution bound")
else:
    print("ERROR: Old proposition bound not found in Chapter 1")

with open(base, "w") as f:
    f.write(c)
