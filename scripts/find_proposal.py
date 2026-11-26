with open("/mnt/c/veripen/docs/proposal_alignment.md", "r") as f:
    c = f.read()

idx = c.find("## Status and Remaining Work")
if idx >= 0:
    print(f"Found at position {idx}")
    print(repr(c[idx:idx+500]))
else:
    print("Not found")
