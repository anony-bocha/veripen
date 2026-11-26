with open("/mnt/c/veripen/src/veripen/benchmarks/metrics.py", "r") as f:
    lines = f.readlines()

# Fix line 78 (index 77): run_false_positive += run_fp -> if run_fp > 0: run_false_positive += 1
# Fix line 79 (index 78): run_false_negative += run_fn -> if run_fn > 0: run_false_negative += 1

new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    if "run_false_positive += run_fp" in line:
        new_lines.append("        if run_fp > 0:\n")
        new_lines.append("            run_false_positive += 1\n")
        i += 1
    elif "run_false_negative += run_fn" in line:
        new_lines.append("        if run_fn > 0:\n")
        new_lines.append("            run_false_negative += 1\n")
        i += 1
    else:
        new_lines.append(line)
        i += 1

with open("/mnt/c/veripen/src/veripen/benchmarks/metrics.py", "w") as f:
    f.writelines(new_lines)
print("metrics.py FIXED")
