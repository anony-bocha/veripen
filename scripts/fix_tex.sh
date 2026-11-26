#!/bin/bash
# Iteratively detect missing LaTeX packages in the VeriPen thesis and install
# them with TinyTeX.  Stops when main.pdf is produced or when no progress can
# be made.
TL="$HOME/.TinyTeX/bin/x86_64-linux"
cd /mnt/c/veripen/thesis || exit 1

for i in $(seq 1 40); do
  rm -f main.log main.aux main.pdf
  "$TL/pdflatex" -interaction=nonstopmode main.tex > /tmp/tex_loop.log 2>&1
  if [ -f main.pdf ]; then
    echo "COMPILED after $i passes"
    exit 0
  fi
  missing=$(grep -m1 "not found" /tmp/tex_loop.log | sed -E "s/.*File .([^']+)' not found.*/\1/")
  if [ -z "$missing" ]; then
    echo "NO MISSING PACKAGE PARSED; last log lines:"
    tail -25 /tmp/tex_loop.log
    exit 1
  fi
  # Search for an exact file basename match first (avoiding bundles that
  # merely mention the file), then fall back to a same-named package.
  pkg=$("$TL/tlmgr" search --global --file "$missing" 2>/dev/null | awk -v want="$missing" '
    /:$/ {p = $0; sub(/:$/, "", p); next}
    {gsub(/^[ \t]+/, ""); if ($0 ~ "/" want "$") {print p; exit}}
  ')
  name=${missing%.sty}
  if [ -z "$pkg" ]; then
    pkg=$name
  fi
  echo "round $i: installing $pkg for $missing"
  "$TL/tlmgr" install "$pkg" > /tmp/tlmgr_loop.log 2>&1 || true
  if grep -q "not present in repository" /tmp/tlmgr_loop.log; then
    echo "round $i: $pkg not in repository; trying $name"
    "$TL/tlmgr" install "$name" > /tmp/tlmgr_loop.log 2>&1 || true
  fi
  if grep -q "not present in repository" /tmp/tlmgr_loop.log; then
    echo "could not install $missing from this repository"
    exit 1
  fi
done
echo "gave up after 40 rounds"
exit 1
