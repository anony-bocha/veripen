#!/usr/bin/env python3
with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find all lines containing "The proposal's bound"
for i, line in enumerate(lines):
    if "The proposal's bound" in line:
        print(f"Line {i+1}: {line.rstrip()}")