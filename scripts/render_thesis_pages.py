#!/usr/bin/env python3
"""Render selected thesis PDF pages to PNG for visual inspection."""

from __future__ import annotations

import sys
from pathlib import Path

import pypdfium2 as pdfium


def main() -> int:
    pdf_path = Path(sys.argv[1] if len(sys.argv) > 1 else "thesis/main.pdf")
    pages = [int(value) for value in sys.argv[2:]] or [1, 32, 35]
    out_dir = pdf_path.parent / "figures" / "render"
    out_dir.mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(str(pdf_path))
    for page_number in pages:
        page = document[page_number - 1]
        bitmap = page.render(scale=2.0)
        image = bitmap.to_pil()
        target = out_dir / f"page_{page_number:03d}.png"
        image.save(target)
        print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
