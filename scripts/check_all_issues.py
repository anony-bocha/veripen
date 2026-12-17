#!/usr/bin/env python3
"""Check current state of all thesis files for remaining issues"""

import re
import os

base_dir = "/mnt/c/veripen/thesis"

def check_file(filepath):
    print(f"\n=== {filepath} ===")
    with open(f"{base_dir}/{fname}", "r") as f:
        content = f.read()
    
    # Check for 2.2e-13 (old wrong value)
    if "2.2\\times10^{-13}" in c or "2.2\\times 10^{-13}" in c or "2.2\\times10^{-13}" in c:
        print("  [ERROR] Still has 2.2×10^-13 bound")
    else:
        print("  OK: No 2.2e-13 found")
    
    # Check for 4.34e-13 (correct)
    if "4.34\\times10^{-13}" in c or "4.34\\times 10^{-13}" in c:
        print("  OK: 4.34e-13 found")
    else:
        print("  MISSING: 4.34e-13 not found")
    
    # Check for "not run" references
    if "not run" in c.lower() or "not executed" in c.lower():
        print("  WARNING: 'not run' or 'not executed' still found")
    else:
        print("  OK: No 'not run' text")
    
    # Check for "not executed"
    if "not executed" in c:
        print("  WARNING: 'not executed' found")
    else:
        print("OK: No 'not executed' found")
    
    # Check for "not run"
    if "not run" in c.lower():
        print("WARNING: 'not run' still found")
    else:
        print("OK: No 'not run' text")

# Check each chapter
for fname in ["chapters/01_introduction.tex", "chapters/02_literature.tex", 
              "chapters/03_methodology.tex", "chapters/04_implementation.tex",
              "chapters/05_evaluation.tex", "chapters/06_conclusion.tex",
              "appendices/e_proposal_compliance.tex", "main.tex"]:
    print(f"\n{'='*60}")
    print(f"Checking: {fname}")
    try:
        with open(f"/mnt/c/veripen/thesis/{fname}", "r") as f:
            content = f.read()
        if "2.2\\times 10^{-13}" in c or "2.2\\times 10^{-13}" in c or "2.2×10^-13" in c or "2.2×10^{-13}" in c:
            print("  FOUND: old bound 2.2e-13")
        else:
            print("OK: No old 2.2e-13 bound")
        if "4.34\\times10^{-13}" in c or "4.34\\times 10^{-13}" in c:
            print("OK: New bound 4.34e-13 present")
        else:
            print("MISSING: 4.34e-13 not found")
        if "not run" in c.lower():
            print("WARNING: 'not run' still present")
        else:
            print("OK: No 'not run'")
    except Exception as e:
        print(f"Error reading {fname}: {e}")
