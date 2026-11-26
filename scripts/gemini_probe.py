#!/usr/bin/env python3
"""Tiny direct Gemini API probe used to diagnose model/latency issues."""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path


def _key() -> str:
    env = Path(__file__).resolve().parents[1] / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("VERIPEN_LLM_API_KEY="):
                return line.split("=", 1)[1].strip()
    raise SystemExit("VERIPEN_LLM_API_KEY not found")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gemini-3.8-flash")
    parser.add_argument("--max-tokens", type=int, default=64)
    parser.add_argument("--prompt", default='Reply with exactly {"ok": true}')
    args = parser.parse_args()

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{args.model}:generateContent?key={_key()}"
    )
    payload = {
        "contents": [{"parts": [{"text": args.prompt}]}],
        "generationConfig": {
            "maxOutputTokens": args.max_tokens,
            "temperature": 0.0,
        },
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.time()
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            body = response.read().decode("utf-8")
            print(f"status={response.status} elapsed={time.time() - start:.1f}s")
            for name, value in response.headers.items():
                print(f"header {name}: {value}")
            print(body[:4000])
            return 0
    except urllib.error.HTTPError as exc:
        print(f"HTTP {exc.code} elapsed={time.time() - start:.1f}s")
        print(exc.read().decode("utf-8")[:4000])
        return 1
    except Exception as exc:  # noqa: BLE001 - diagnostic script
        print(f"{type(exc).__name__}: {exc} elapsed={time.time() - start:.1f}s")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
