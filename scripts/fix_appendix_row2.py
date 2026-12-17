#!/usr/bin/env python3
"""Fix Appendix E row 2 - update 2.2e-13 to 4.34e-13"""

with open("/mnt/c/veripen/thesis/appendices/e_proposal_compliance.tex", "r") as f:
    c = f.read()

old = "\\$2.2\\times10^{-13}\\) at \\$N=62\\$, \\$L=10^{6}\\)"
new = "\\$4.34\\times10^{-13}\\) at \\$N=62\\$, \\$L=10^{6}\\)"

if old in c:
    c = c.replace(old, new)
    with open("/mnt/c/veripen/thesis/appendices/e_proposal_compliance.tex", "w") as f:
        f.write(c)
    print("Appendix E row 2 FIXED: 2.2e-13 -> 4.34e-13")
else:
    print("ERROR: Could not find old text in Appendix E row 2")
    # Debug: find what's there
    for i, line in enumerate(c.split("\\\\\\\\")):
        if "2.2\\times" in line:
            print(f"Line contains 2.2: {line[:100]}")
