#!/usr/bin/env python3
"""Fix all remaining thesis issues"""
import re

# Fix Chapter 3 - Proposition 1 section
with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    c = f.read()

# Fix 1: Remove duplicate Proposition 1 paragraphs
# Count occurrences
count_props = c.count("The proposal's bound")
print(f"Found {count_posix} occurrences of 'The proposal's bound'")
# Actually just fix what we see - lines 190-196 have duplicate

# Read whole file
with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find line numbers with "The proposal's bound"
prop_lines = [i for i, l in enumerate(lines) if "The proposal's bound" in line]
print(f"Found 'The proposal's bound' at lines: {[i+1 for i in prop_lines]}")

# Keep first occurrence at line 190 (index 189), remove subsequent ones
# Find the range to delete: from start of second occurrence to end of that paragraph section
if len(prop_idxs) > 1:
    # Keep first occurrence (index prop_idxs[0]), remove rest
    first_keep = prop_idxs[0]
    # Find end of first block - look for "\\section{Recall" after prop_idxs[0]
    end_idx = None
    for i in range(prop_idxs[0] + 1, len(lines)):
        if "\\section{" in lines[i]:
            end_idx = i
            break
    if end_idx:
        lines = lines[:prop_idxs[0]+1] + lines[end_idx:]
        print(f"Removed {end_idx - prop_idxs[0] - 1} lines between {prop_idxs[0]+1} and {end_idx}")
    else:
        print("Could not find end of first block")
else:
    print("Only one occurrence found - good")

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(lines)

print("Done fixing duplicate Proposition 1")