#!/usr/bin/env python3
# Fix duplicate Proposition 1 paragraph in methodology.tex

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find the start of Proposition 1 section
start_idx = None
for i, line in enumerate(lines):
    if "Each nonce \\$X,Y\\$ is sampled independently" in line:
        start_idx = i
        break

if start_idx is None:
    print("ERROR: Could not find start of Proposition 1 section")
    exit(1)

print(f"Found start at line {start_idx + 1} (0-indexed: {start_idx})")

# Find the end of first block - look for "The proposal's bound" which starts the duplicate
end_idx = None
for i in range(start_idx + 1, len(lines)):
    if "The proposal's bound" in lines[i]:
        end_idx = i
        break

if end_idx is None:
    print("ERROR: Could not find end of first block")
    exit(1)

print(f"Found end at line {end_idx + 1} (0-indexed: {end_idx})")

# The duplicate block is lines [end_idx:end_idx+8] approximately (lines 229-236 in 1-indexed)
# We want to KEEP lines 1 through end_idx (0-indexed up to end_idx-1)
# And then continue from end_idx onwards

# Actually we want to remove lines from end_idx onwards that are part of the duplicate block
# The duplicate block is lines 229-236 (indices 228-235)
# We want to keep lines 1-228 (indices 0-227) and lines 237 onwards (indices 236+)

new_lines = lines[:end_idx] + lines[end_idx + 1:]  # Remove line at end_idx only

# Actually we need to remove lines 229-236 (indices 228-235)
# So we keep lines[:228] + lines[236:]
new_lines = lines[:end_idx] + lines[end_idx + 1:]

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print("Duplicate Proposition 1 paragraph removed")
print(f"Original line count: {len(lines)}, New line count: {len(new_lines)}")