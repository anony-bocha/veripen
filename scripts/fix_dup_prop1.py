#!/usr/bin/env python3
"""Fix Proposition 1 - remove duplicate paragraph"""

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "r") as f:
    lines = f.readlines()

# Find line with "The proposal's bound" (second occurrence)
start_idx = None
end_idx = None
for i, line in enumerate(lines):
    if "The proposal's bound" in line:
        if start_idx is None:
            start_idx = i  # First occurrence - keep this
        else:
            end_idx = i  # Second occurrence - duplicate starts here
            break

print(f"Found duplicate Proposition 1 block at lines {start_idx+1} to {end_idx}")

# Remove lines from start_idx to end_idx-1 (the duplicate block)
# But we need to keep lines[start_idx] which is the first occurrence
# Actually, we want to remove lines from end_idx onwards if they are part of the duplicate block

# Actually, let's look more carefully. The structure is:
# Line start_idx: "The proposal's bound..." (first occurrence - KEEP)
# ... subsequent lines ...
# Line end_idx: "The proposal's bound" again (start of duplicate)
# ... more lines ...
# Find where the duplicate block ends (next \section or end of paragraph block)

# Let's find where the duplicate section ends
end_of_duplicate = None
for i in range(end_idx + 1, min(end_idx + 30, len(lines)):
    if lines[i].strip().startswith("\\section{"):
        end_idx = i
        break

if end_idx is None:
    # No section found, just remove the duplicate paragraph
    # Remove lines from end_idx (the second "The proposal's bound") 
    # to just before the next \section
    print(f"Keeping lines {start_idx+1} to {end_idx}")
    new_lines = lines[:start_idx + 1] + lines[end_idx:]
else:
    new_lines = lines[:start_idx + 1] + lines[end_idx:]

with open("/mnt/c/veripen/thesis/chapters/03_methodology.tex", "w") as f:
    f.writelines(new_lines)

print(f"Fixed: removed duplicate Proposition 1 paragraph at lines {start_idx+1} to {end_idx}")
