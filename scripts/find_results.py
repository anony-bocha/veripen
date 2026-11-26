with open("/mnt/c/veripen/results/README.md", "r") as f:
    lines = f.readlines()
for i, line in enumerate(lines):
    if "extension-targets" in line:
        print(f"{i+1}: {repr(line)}")
