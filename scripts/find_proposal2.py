with open("/mnt/c/veripen/docs/proposal_alignment.md", "r") as f:
    lines = f.readlines()
for i, line in enumerate(lines):
    if "Status" in line or "Remaining" in line or "Completed" in line or "Blocked" in line:
        print(f"{i+1}: {repr(line)}")
