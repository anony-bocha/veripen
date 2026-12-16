#!/usr/bin/env python3
# Fix all remaining issues in thesis

import os
base = "/mnt/c/veripen/thesis/chapters/03_methodology.tex"
with open(base, "r") as f:
    c = f.read()

# Find and remove duplicate Proposition 1 paragraph blocks
# Find all occurrences of "The proposal's bound"
import re
indices = [i for i in range(len(c)) if c.startswith("The proposal's bound $(L-D_S", i)]
print(f"Found {len(indices)} occurrences of 'The proposal's bound' starting at indices: {indices}")

if len(indices) > 1:
    # Remove all but the first occurrence
    # Work backwards to preserve indices
    for idx in sorted(indices[1:], reverse=True):
        # Find the paragraph end - look for next \\section or end of paragraph
        end_search = c.find("\n\n", i)
        if end_idx == -1 or end_idx > i + 200:
            end_idx = i + 200
        c = c[:i] + c[end_idx:]
        print(f"Removed duplicate at index {i}")

with open(base, "w") as f:
    f.write(c)
print("Done")