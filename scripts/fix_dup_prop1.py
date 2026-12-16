#!/usr/bin/env python3
"""Remove duplicate Proposition 1 paragraph from methodology.tex"""

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find start and end of duplicate block
start_idx = None
end_idx = None

for i, line in enumerate(lines):
    if "The proposal's bound" in line and i > 150:  # Skip first occurrence
        start_idx = i
        break

if start_idx is None:
    print("ERROR: Could not find start of duplicate Proposition 1 block")
    exit(1)

# Find end - look for next \\section{ or blank line after the paragraph
for i in range(start_idx + 1, len(lines)):
    if lines[i].strip() == "" or "\\section{" in lines[i]:
        end_idx = i
        break

if end_idx is None:
    end_idx = len(lines)

print(f"Removing lines {start_idx+1} to {end_idx} (0-indexed: {start_idx} to {end_idx-1})")
print(f"Start line: {lines[start_idx].strip()[:80]}")
print(f"End line: {lines[end_idx-1].strip()[:80] if end_idx < len(lines) else 'EOF'}")

new_lines = lines[:start_idx] + lines[end_idx:]

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print("Proposition 1 duplicate FIXED successfully")
