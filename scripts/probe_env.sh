#!/usr/bin/env bash
set -u
echo "--- python ---"
python3 --version 2>&1 || true
command -v uv || echo "NO_UV"
for v in 3.11 3.12 3.13 3.14; do
  if command -v "python$v" >/dev/null 2>&1; then
    echo "python$v: $(python$v --version 2>&1)"
  fi
done
echo "--- pip ---"
python3 -m pip --version 2>&1 | head -2 || true
echo "--- venv module ---"
python3 -c "import venv; print('venv ok')" 2>&1 || true
echo "--- git ---"
git --version 2>&1 || true
echo "--- docker ---"
docker --version 2>&1 || true
