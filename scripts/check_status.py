#!/usr/bin/env python3
# Check current state of key thesis tables

import re

with open("/mnt/c/veripen/thesis/chapters/05_evaluation.tex", "r") as f:
    c = f.read()

# Check Table 5.7
if "llm\_structured" in c and "llm\_raw" in c:
    print("=== Table 5.7 (tab:llm-ablation) found ===")
    # Show the table
    start = c.find("\\begin{tabular}{@{}lrrrrrrrr@{}}")
    end = c.find("\\end{tabular}", start)
    if start >= 0 and end_idx := c.find("\\end{table}", start):
        print(c[start:end+10])
else:
    print("Table 5.7 not found")

# Check Wilson intervals
print("\n=== Checking Wilson intervals ===")
if "0.910, 1.000" in c:
    print("OK: 39/39 → [0.910, 1.000] found")
else:
    print("MISSING: 0.910, 1.000")
if "0.912, 1.000" in c:
    print("OK: 40/40 → [0.912, 1.000] found")
else:
    print("MISSING: 0.912, 1.000")
if "0.976,1.000" in c:
    print("OK: pooled [0.976,1.000] found")
else:
    print("MISSING: pooled [0.976,1.000]")

# Check Appendix E
print("\n=== Checking Appendix E ===")
with open("/mnt/c/veripen/thesis/appendices/e_proposal_compliance.tex", "r") as f:
    app_e = f.read()
if "4.34\\times10^{-13}" in c or "4.34\\times 10^{-13}" in c:
    print("Appendix E: 4.34e-13 found")
else:
    print("Appendix E: 4.34e-13 MISSING")

# Check Appendix A (determinism)
with open("/mnt/c/veripen/thesis/appendices/b_diagnostic.tex", "r") as f:
    app_b = f.read()
if "not run" in app_b.lower() or "not run" in app_b.lower():
    print("Appendix D: 'not run' still present - needs fix")
else:
    print("Appendix D: OK - no 'not run'")