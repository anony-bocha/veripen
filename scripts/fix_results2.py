with open("/mnt/c/veripen/results/README.md", "r") as f:
    lines = f.readlines()

# Insert new row after line 13 (index 12)
new_row = "| `ablation/gemini-final-160/` | Four-condition generative-planner ablation using Gemini 3.1 Flash-Lite, temperature 0 | 160 runs, 162 probes, 159 labelled TP, 0 probe-level FP/FN, 3 unlabelled infrastructure probes |\n"
lines.insert(13, new_row)

with open("/mnt/c/veripen/results/README.md", "w") as f:
    f.writelines(lines)
print("results/README.md FIXED - added gemini-final-160 row")
