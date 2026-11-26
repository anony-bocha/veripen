with open("/mnt/c/veripen/results/README.md", "r") as f:
    c = f.read()

# Add gemini-final-160 row after extension-targets row
old = """| `extension-targets/20261019T140131Z/` | Extension study: S2-045, Elasticsearch, S2-057, 10 runs each | 20 TP + 10 TN, 0 FP/FN; S2-057 negative case |"""
new = """| `extension-targets/20261019T140131Z/` | Extension study: S2-045, Elasticsearch, S2-057, 10 runs each | 20 TP + 10 TN, 0 FP/FN; S2-057 negative case |\n| `ablation/gemini-final-160/` | Four-condition generative-planner ablation using Gemini 3.1 Flash-Lite, temperature 0 | 160 runs, 162 probes, 159 labelled TP, 0 probe-level FP/FN, 3 unlabelled infrastructure probes |"""

if old in c:
    c = c.replace(old, new)
    with open("/mnt/c/veripen/results/README.md", "w") as f:
        f.write(c)
    print("results/README.md FIXED")
else:
    print("results/README.md: old text not found")
    # Show what's in the table
    import re
    table_match = re.search(r"\| `extension-targets.*?\|", c)
    if table_match:
        print(f"Found: {table_match.group()[:200]}")
