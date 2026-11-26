#!/usr/bin/env bash
# Run the primary pilot. Requires Docker Engine in WSL and the pinned images.
set -euo pipefail
cd /mnt/c/veripen
. .venv/bin/activate

veripen run \
  --config configs/experiments/pilot.yaml \
  --start-targets \
  --runs "${1:-5}"
