#!/bin/bash
cd /mnt/c/veripen
.venv/bin/veripen run --config configs/experiments/llm_loop.yaml --model gemini/gemini-3.1-flash-lite > /tmp/opencode-logs/loop_final.log 2>&1
echo "LOOP_EXIT=$?"
