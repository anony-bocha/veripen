#!/usr/bin/env python3
# Final verification - check all thesis sections for consistency

with open("/mnt/c/veripen/thesis/chapters/05_evaluation.tex", "r") as f:
    c5 = f.read()

# Check key numbers match
checks = [
    ("159/159", "TP count"),
    ("4.34\times10^{-13}", "FP bound"),
    (r"2^{-(N-1)}", "exponent"),
    ("159/159", "labelled TP"),
    ("zero false positives", "FP count"),
]

for label, text in checks:
    if text in c5:
        print(f"FOUND: {label}")
    else:
        print(f"MISSING: {label}")
