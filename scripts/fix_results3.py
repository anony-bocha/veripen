with open("/mnt/c/veripen/results/README.md", "r") as f:
    c = f.read()

old = """- `plots/` — generated figures; the two embedded in the manuscript are also
  copied to `thesis/figures/`.

`verification-baselines/` directories are produced by"""

new = """- `plots/` — generated figures; the two embedded in the manuscript are also
  copied to `thesis/figures/`.

### Geminal ablation note

The `gemini-final-160/` ablation contains no labelled negative probes. Its
false-positive rate is therefore **undefined**, not zero. The three unlabelled
probes are documented infrastructure events and are excluded from the labelled
confusion matrix.

`verification-baselines/` directories are produced by"""

if old in c:
    c = c.replace(old, new)
    with open("/mnt/c/veripen/results/README.md", "w") as f:
        f.write(c)
    print("results/README.md: FPR note added")
else:
    print("results/README.md: old text not found")
