#!/usr/bin/env python3
"""Print the page count of a PDF using the /Count entries.

This is a dependency-free approximation for the thesis build loop; it is not a
general PDF parser.
"""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "main.pdf")
    try:
        from pypdf import PdfReader  # type: ignore[import-not-found]

        pages = len(PdfReader(path).pages)
        print(f"file: {path}")
        print(f"pages: {pages}")
        return 0
    except Exception as exc:  # pragma: no cover - diagnostic helper
        print(f"pypdf unavailable or failed ({exc}); using /Count scan")
    import re

    data = path.read_bytes()
    counts = [int(value) for value in re.findall(rb"/Count\s+(\d+)", data)]
    print(f"file: {path}")
    print(f"max /Count: {max(counts) if counts else 'unknown'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
