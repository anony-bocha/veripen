"""Allow ``python -m veripen``."""

from veripen.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
