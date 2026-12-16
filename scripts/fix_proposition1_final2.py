#!/usr/bin/env python3
"""Fix duplicate Proposition 1 paragraph in methodology.tex - FIXED VERSION"""

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find start and end indices
start_idx = None
end_idx = None

for i, line in enumerate(lines):
    if "Each nonce \\$X,Y\\$ is sampled independently" in line:
        start_idx = i
    if start_idx is not None and "The proposal's bound" in line:
        end_idx = i
        break

if start_idx is None:
    print("ERROR: Could not find start line")
    exit(1)

if end_idx is None:
    print("ERROR: Could not find end line")
    exit(1)

print(f"Keeping lines {start_idx+1} to {end_idx} (0-indexed: {start_idx} to {end_idx-1})")
print(f"Removing lines {end_idx+1} onwards in this block (0-indexed: {end_idx})")

new_lines = lines[:start_idx] + lines[end_idx + 1:]

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print("Proposition 1 section FIXED successfully")
