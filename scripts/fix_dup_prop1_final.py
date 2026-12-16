#!/usr/bin/env python3
# Fix duplicate Proposition 1 paragraph in methodology.tex

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Remove lines 229-236 (1-indexed), which are duplicate of Proposition 1 discussion
# Lines 229-236 correspond to indices 228-235
new_lines = lines[:228] + lines[236:]

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print("Removed duplicate Proposition 1 paragraph (lines 229-236)")
