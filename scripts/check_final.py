#!/usr/bin/env python3
"""Check current state of thesis issues"""
import re

with open("/mnt/c/veripen/thesis/chapters/05_evaluation.tex", "r") as f:
    c5 = f.read()

print("=== Table 5.7 (tab:llm-ablation) ===")
if "llm_structured" in c5 and "llm_raw" in c5:
    print("  Found llm_structured and llm_raw")
else:
    print("MISSING: llm_structured/llm_raw")

print("\n=== Checking Wilson intervals ===")
if "0.910, 1.000" in c5:
    print("OK: 39/39 → [0.910, 1.000] found")
else:
    print("MISSING: 0.910, 1.000")
if "0.912, 1.000" in c5:
    print("OK: 40/40 → [0.912, 1.000] found")
else:
    print("MISSING: 0.912, 1.000")
if "0.976,1.000" in c5:
    print("OK: pooled [0.976,1.000] found")
else:
    print("MISSING: pooled [0.976,1.000]")

# Check Appendix E
print("\n=== Checking Appendix E ===")
with open("/mnt/c/veripen/thesis/appendices/e_proposal_compliance.tex", "r") as f:
    e = f.read()
if "4.34\\times10^{-13}" in c5:
    print("Chapter 5: 4.34e-13 found")
else:
    print("Chapter 5: 4.34e-13 MISSING")

# Check Appendix E rows
if "2.2\\times10^{-13}" in c or "2\\.2\\times10^{-13}" in c:
    print("Appendix E: 2.2e-13 STILL PRESENT - NEEDS FIX")
else:
    print("Appendix E: No 2.2e-13 found (good)")