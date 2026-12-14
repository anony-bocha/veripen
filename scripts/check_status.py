#!/usr/bin/env python3
# Check current state of key thesis sections

import re

with open("C:/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    c3 = f.read()

with open("/mnt/c/veripen/thesis/chapters/05_evaluation.tex", "r") as f:
    c5 = f.read()

with open("/mnt/c/veripen/thesis/chapters/06_conclusion.tex", "r") as f:
    c6 = f.read()

with open("/mnt/c/veripen/thesis/chapters/02_literature.tex", "r") as f:
    c2 = f.read()

print("=== CHAPTER 3 - Proposition 1 ===")
# Find Proposition 1
idx = c3.find("Proposition[Soundness")
if idx >= 0:
    print("  Proposition 1 found at line", c3[:idx].count("\n") + 1)
else:
    print("  Proposition 1 NOT found")

# Check for triangular distribution
if "triangular" in c3:
    print("  Triangular distribution mentioned: YES")
else:
    print("  Triangular distribution: NOT FOUND")

if "2^{-(N-1)}" in c3 or "2^{-(N-1}" in c:
    print("  Max probability 2^{-(N-1)}: FOUND")
else:
    print("  Max probability 2^{-(N-1)}: NOT FOUND")

# Check LLM judge ground truth
with open("/mnt/c/veripen/src/veripen/oracles/llm_judge.py", "r") as f:
    llm = f.read()
if "ground_truth=None" in llm:
    print("\nLLM Judge: ground_truth=None - FIXED")
else:
    print("LLM Judge: ground_truth check issue - NOT FIXED")

# Check harness
with open("/mnt/c/veripen/src/veripen/benchmarks/harness.py", "r") as f:
    h = f.read()
if "ground_truth_checker = build_ground_truth" in h:
    print("Harness: separate ground_truth_checker - FIXED")
else:
    print("Harness: ground truth not separated - NOT FIXED")

if "ground_truth=NoGroundTruth()" in h:
    print("Harness: NoGroundTruth passed to oracle - FIXED")
else:
    print("Harness: NoGroundTruth not passed - NOT FIXED")

if "ground_truth.check" not in h:
    print("Harness: No direct gt.check() call - FIXED")
else:
    print("Harness: Still calls gt.check() directly - NOT FIXED")

print("\nDone checking.")
