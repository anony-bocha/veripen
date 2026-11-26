#!/usr/bin/env python3
"""Dump the thesis PDF text and report placeholder-like strings."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from pypdf import PdfReader


def main() -> int:
    pdf = Path(sys.argv[1] if len(sys.argv) > 1 else "thesis/main.pdf")
    out = pdf.with_suffix(".txt")
    reader = PdfReader(pdf)
    chunks = []
    for index, page in enumerate(reader.pages, start=1):
        chunks.append(f"\n===== PAGE {index} =====\n")
        chunks.append(page.extract_text() or "")
    text = "".join(chunks)
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out} ({len(text)} chars, {len(reader.pages)} pages)")
    patterns = ["TODO", "placeholder", "not run", "n/a", "FIXME", "XXX"]
    for pattern in patterns:
        matches = [m.start() for m in re.finditer(re.escape(pattern), text)]
        print(f"{pattern!r}: {len(matches)} occurrence(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
