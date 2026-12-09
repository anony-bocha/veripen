#!/bin/bash
cd /mnt/c/veripen
for d in results/llm-loop-s2057/*/; do
    echo -n "$d: "
    wc -l < "$d/summaries.jsonl" 2>/dev/null || echo "0"
done
echo "---"
for d in results/verification-baselines/*/; do
    echo -n "$d: "
    wc -l < "$d/probes_partial.jsonl" 2>/dev/null || echo "0"
done