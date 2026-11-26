#!/usr/bin/env python3
"""Seed a document so Elasticsearch script_fields are evaluated."""
from __future__ import annotations

import sys

import httpx


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8085"
    response = httpx.put(
        f"{base}/veripen/doc/1",
        json={"name": "veripen-seed", "purpose": "script-field evaluation"},
        timeout=10.0,
    )
    print(response.status_code, response.text)
    return 0 if response.status_code < 300 else 1


if __name__ == "__main__":
    raise SystemExit(main())
