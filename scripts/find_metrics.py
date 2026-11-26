with open("/mnt/c/veripen/src/veripen/benchmarks/metrics.py", "r") as f:
    lines = f.readlines()
for i, line in enumerate(lines):
    if "run_false_positive" in line or "run_false_negative" in line:
        print(f"{i+1}: {repr(line)}")
