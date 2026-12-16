#!/usr/bin/env python3
# Fix Proposition 1 - replace lines 163-236 (0-indexed: 162-235) with correct content

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

print(f"Total lines: {len(lines)}")

# Show what's around lines 162-236 (0-indexed 162-235)
print("Lines 163-236 (0-indexed 162-235):")
for i in range(162, min(236, len(lines))):
    print(f"Line {i+1}: {lines[i].rstrip()}")
print("...")
for i in range(228, 240):
    if i < len(lines):
        print(f"Line {i+1}: {lines[i].rstrip()}")
