#!/bin/bash
# Build the VeriPen thesis with the TinyTeX installation used for this project.
# Runs the full pdflatex/bibtex/pdflatex/pdflatex sequence so it works from a
# clean checkout as well as an incremental rebuild.
TL="$HOME/.TinyTeX/bin/x86_64-linux"
cd /mnt/c/veripen/thesis || exit 1

"$TL/pdflatex" -interaction=nonstopmode main.tex > /tmp/tex_pass1.log 2>&1 || true
"$TL/bibtex" main > /tmp/bibtex.log 2>&1 || true
"$TL/pdflatex" -interaction=nonstopmode main.tex > /tmp/tex_pass2.log 2>&1 || true
"$TL/pdflatex" -interaction=nonstopmode main.tex > /tmp/tex_pass3.log 2>&1 || true

echo "=== PDF ==="
ls -la main.pdf 2>&1
echo "=== bibtex log (tail) ==="
tail -5 /tmp/bibtex.log
echo "=== undefined citations/references ==="
grep -E "Citation .* undefined|Reference .* undefined" /tmp/tex_pass3.log || echo "none"
echo "=== fatal errors ==="
grep "Fatal error" /tmp/tex_pass3.log || echo "none"
echo "=== warning count ==="
grep -c "Warning" /tmp/tex_pass3.log || true
echo "=== overfull boxes (count) ==="
grep -c "Overfull" /tmp/tex_pass3.log || true
