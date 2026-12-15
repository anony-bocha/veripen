#!/bin/bash
cd /mnt/c/veripen/thesis
echo "Building thesis..."
/mnt/c/veripen/.TinyTeX/bin/x86_64-linux/pdflatex -interaction=nonstopmode main.tex 2>&1 | tail -20
/mnt/c/veripen/.TinyTeX/bin/x86_64-linux/bibtex main > /tmp/bibtex.log 2>&1 || true
/mnt/c/veripen/.TinyTeX/bin/x86_64-linux/pdflatex -interaction=nonstopmode main.tex > /tmp/tex_pass2.log 2>&1 || true
/mnt/c/veripen/.TinyTeX/bin/x86_64-linux/pdflatex -interaction=nonstopmode main.tex > /tmp/tex_pass3.log 2>&1 || true
echo "Build complete"
ls -la main.pdf 2>&1