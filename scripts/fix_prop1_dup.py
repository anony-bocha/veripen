#!/usr/bin/env python3
"""Fix duplicate Proposition 1 paragraph in methodology.tex"""

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find start and end indices of the duplicate Proposition 1 paragraph
start_idx = None
end_idx = None

for i, line in enumerate(lines):
    if "Each nonce \\$X,Y\\$ is sampled independently" in line:
        if start_idx is None:
            start_idx = i  # First occurrence - keep this one
    if "The proposal's bound" in line and i > start_idx:
        end_idx = i  # Second occurrence - this is the duplicate start
        break

if start_idx is None:
    print("ERROR: Could not find start line")
    exit(1)

if end_idx is None:
    print("ERROR: Could not find end line (duplicate paragraph)")
    exit(1)

print(f"Keeping lines {start_idx+1} to {end_idx} (1-indexed: lines {start_idx+1} through {end_idx})")
print(f"Removing lines {end_idx+1} onwards in duplicate block")

new_lines = lines[:start_idx + 1] + lines[end_idx:]

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print("Proposition 1 duplicate FIXED successfully")
