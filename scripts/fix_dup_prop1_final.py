#!/usr/bin/env python3
"""Fix duplicate Proposition 1 paragraph in methodology.tex"""

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find lines containing "The proposal's bound"
prop_lines = []
for i, line in enumerate(lines):
    if "The proposal's bound" in line:
        print(f"Line {i+1}: {line.rstrip()}")
        prop_lines.append(i)

print(f"\nFound {len(prop_lines)} occurrences of 'The proposal's bound'")

# If there are duplicates (more than 1), we need to remove all but the first
if len(prop_idxs) > 1:
    # Keep the first occurrence, remove lines start_idx+1 to end_idx
    # where end_idx is the line BEFORE the second occurrence
    print(f"Keeping lines up to {start_idx+1}, removing lines {start_idx+2} to {end_idx+1}")
    # Actually we need to remove lines from start_idx+1 to end_idx (the duplicate block)
    new_lines = lines[:start_idx+1] + lines[end_idx+1:]
    with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
        f.writelines(new_lines)
    print("Fixed duplicate Proposition 1 paragraph")
else:
    print("Only one occurrence found - no duplicate to fix")