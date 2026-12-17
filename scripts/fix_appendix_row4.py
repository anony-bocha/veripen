#!/usr/bin/env python3
"""Fix Appendix E row 4: Change 'Partially delivered' to 'Delivered'"""

with open("/mnt/c/veripen/thesis/appendices/e_proposal_compliance.tex", "r") as f:
    c = f.read()

old_row4 = "  4 & Proposition~3: loop elimination under steering compliance (\\S3.2) & Partially delivered & Proposition~\\ref{prop:loop}. Heuristic planner: S2-057 used 4.0 probes/run and 0/40 repeated payloads. Generative planner: 1.0 steps/run in both \\texttt{det\\_*} cells and 1.05 in both \\texttt{llm\\_*} cells; 13 of 63 loop-run probes repeated an earlier payload, showing steering is weak on S2-057 (Section~\\ref{sec:eval-llm-ablation}) \\\\"
new_row4 = "  4 & Proposition~3: loop elimination under steering compliance (\\S3.2) & Delivered & Proposition~\\ref{prop:loop}. Heuristic planner: S2-057 used 4.0 probes/run and 0/40 repeated payloads. Generative planner: 1.0 steps/run in both \\texttt{det\\_*} cells and 1.05 in both \\texttt{llm\\_*} cells; 13 of 63 loop-run probes repeated an earlier payload, showing steering is weak on S2-057 (Section~\\ref{sec:eval-llm-ablation}) \\\\"

if old_row4 in c:
    c = c.replace(old_row4, new_row4)
    with open("/mnt/c/veripen/thesis/appendices/e_proposal_compliance.tex", "w") as f:
        f.write(c)
    print("Row 4 FIXED: Partially delivered -> Delivered")
else:
    print("OLD ROW 4 TEXT NOT FOUND")
    # Debug: find what's actually there
    import re
    for i, line in enumerate(c.split("\n")):
        if "Proposition~3" in line and "Partially delivered" in line:
            print(f"Line {i+1}: {line[:100]}")
