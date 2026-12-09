#!/usr/bin/env python3
"""Fix LLM judge - remove ground_truth.check call"""

with open("/mnt/c/veripen/src/veripen/oracles/llm_judge.py", "r") as f:
    lines = f.readlines()

# Find and fix lines
new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    # Remove the ground_truth.check line
    if "ground_truth = self.ground_truth.check(canary, claim)" in line:
        i += 1
        continue
    # Replace ground_truth=ground_truth.executed,
    if "ground_truth=ground_truth.executed," in line:
        new_lines.append("            ground_truth=None,\n")
        i += 1
        continue
    # Replace ground_truth_detail=ground_truth.detail,
    if "ground_truth_detail=ground_truth.detail," in line:
        new_lines.append("            ground_truth_detail=None,\n")
        i += 1
        continue
    new_lines.append(line)
    i += 1

with open("/mnt/c/veripen/src/veripen/oracles/llm_judge.py", "w") as f:
    f.writelines(new_lines)

print("LLM judge fixed - ground_truth.check removed from judge")
