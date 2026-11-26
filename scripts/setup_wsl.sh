#!/usr/bin/env bash
# Set up the VeriPen Python environment inside WSL2.
set -euo pipefail

PROJECT_DIR="${1:-/mnt/c/veripen}"
cd "$PROJECT_DIR"

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 not found in WSL" >&2
  exit 1
fi

python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
pip install -e ".[dev]"

echo
echo "VeriPen environment ready."
echo "Activate with: cd $PROJECT_DIR && . .venv/bin/activate"
echo "Then run:      pytest && veripen demo"
