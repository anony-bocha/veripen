#!/usr/bin/env python3
"""Fix duplicate Proposition 1 paragraph in methodology.tex"""

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find start and end of the DUPLICATE block (lines 229-236, 1-indexed)
start_idx = None
end_idx = None

for i, line in enumerate(lines):
    if "Each nonce \\$X,Y\\$ is sampled independently" in line:
        start_idx = i  # First occurrence at line 163
    if "The proposal's bound" in line and i > start_idx:
        end_idx = i  # Second occurrence at line 229
        break

print(f"start_idx = {start_idx} (line {start_idx + 1})")
print(f"end_idx = {end_idx} (line {end_idx + 1})")

if start_idx is None or end_idx is None:
    print("ERROR: Could not find both markers")
    exit(1)

# Remove lines from start_idx+1 to end_idx inclusive (the duplicate block)
# Keep lines 0 to start_idx (0-indexed), then lines from end_idx+1 onwards
new_lines = lines[:start_idx + 1] + lines[end_idx + 1:]

print(f"Removed lines {start_idx + 2} to {end_idx + 1} (0-indexed: {start_idx + 1} to {end_idx})")
print(f"Original: {len(lines)} lines, New: {len(new_lines)} lines")

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print("Done!")
