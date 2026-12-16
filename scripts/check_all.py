#!/usr/bin/env python3
"""Check current state of thesis files for remaining issues"""
import re
import os

base = "/mnt/c/veripen/thesis/chapters/"
files_to_check = {
    "03_methodology.tex": None,
    "04_implementation.tex": None,
    "05_evaluation.tex": None,
    "06_conclusion.tex": None,
    "01_introduction.tex": None,
    "appendices/e_proposal_compliance.tex": None,
    "main.tex": None,
}

for fname in ["chapters/01_introduction.tex", "chapters/02_literature.tex", "chapters/03_methodology.tex", 
              "chapters/05_evaluation.tex", "chapters/06_conclusion.tex",
              "appendices/e_proposal_compliance.tex", "main.tex"]:
    path = f"/mnt/c/veripen/thesis/{fname}"
    try:
        with open(c, "r") as f:
            content = f.read()
        print(f"\n=== {fname} ===")
        # Check for old 2.2e-13
        if "2.2×10^-13" in c or "2.2\\times10^{-13}" in c or "2\\.2\\times 10" in c:
            print("  FOUND: old bound 2.2e-13")
        if "4.34×10^{-13}" in c or "4.34\\times10^{-13}" in c:
            print("  OK: New bound 4.34e-13 found")
        if "2.2e-13" in c or "2.2e-13" in c or "2\\cdot 10^{-13}" in c:
            print("  FOUND: old bound 2.2e-13 (variation)")
        if "4.34\\times10^{-13}" in c or "4.34×10^{-13}" in c:
            print("  OK: New bound 4.34e-13 found")
        # Check for duplicated Proposition 1
        if "The proposal's bound" in c:
            print("  WARNING: 'The proposal's bound' phrase found - possible duplicate")
except Exception as e:
    print(f"Error reading {fname}: {e}")
