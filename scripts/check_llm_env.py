#!/usr/bin/env python3
"""Report whether the optional LLM integration can be imported."""

from __future__ import annotations

import importlib


def main() -> int:
    try:
        litellm = importlib.import_module("litellm")
        print("litellm:", getattr(litellm, "__version__", "unknown"))
    except Exception as exc:  # pragma: no cover - environment probe
        print("litellm: not available:", exc)

    for module in ("veripen.agents.llm", "veripen.oracles.llm_judge"):
        try:
            importlib.import_module(module)
            print(f"{module}: import ok")
        except Exception as exc:  # pragma: no cover - environment probe
            print(f"{module}: import failed: {exc}")

    from veripen.core.config import Settings

    settings = Settings()
    print("llm_api_key_configured:", bool(settings.llm_api_key))
    print("llm_model:", settings.llm_model or "(unset)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
