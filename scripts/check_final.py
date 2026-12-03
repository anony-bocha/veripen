from pathlib import Path
for d in sorted(Path('/mnt/c/veripen/results/verification-baselines').iterdir()):
    if d.is_dir():
        f = d / 'probes_partial.jsonl'
        n = len(f.read_text().splitlines()) if f.exists() else 0
        print(f'{d.name}: {n} lines')
for d in sorted(Path('/mnt/c/veripen/results/llm-loop-s2057').iterdir()):
    if d.is_dir():
        f = d / 'summaries.jsonl'
        n = len(f.read_text().splitlines()) if f.exists() else 0
        print(f'{d.name}: {n} summary rows')
