#!/usr/bin/env python3
"""Fix Proposition 1 duplicate in methodology.tex"""

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find start and end indices for the first proposition 1 block
start_idx = None
end_idx = None

for i, line in enumerate(lines):
    if "Each nonce $X,Y$ is sampled independently" in line:
        start_idx = i
        break

if start_idx is None:
    print("ERROR: Could not find start line")
    # Print lines around 162-165 to debug
    for i in range(155, 170):
        if i < len(lines):
            print(f"Line {i+1}: {lines[i][:100]}")
    exit(1)

# Find end of first block - look for next \section{ after prop_idxs[0]
for i in range(start_idx + 1, len(lines)):
    if "\\section{" in lines[i]:
        end_idx = i
        break

if end_idx is None:
    print("ERROR: Could not find end of first block")
    exit(1)

print(f"Keeping lines {start_idx+1} to {end_idx} (0-indexed: {start_idx} to {end_idx-1})")
print(f"Removing lines {end_idx+1} onwards in this block")

new_lines = lines[:start_idx + 1] + lines[end_idx:]

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print("Proposition 1 section FIXED successfully")
