#!/bin/bash
cd /mnt/c/veripen
.venv/bin/python scripts/verification_baselines.py --probes 100 --llm-judge > /tmp/opencode-logs/baseline_rerun.log 2>&1
echo "BASELINE_EXIT=$?"
