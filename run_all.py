#!/usr/bin/env python3
"""
VeriPen Master Runner — single entry point for the full pipeline.

Usage:
    python run_all.py --step all
    python run_all.py --step install
    python run_all.py --step check
    python run_all.py --step mock
    python run_all.py --step baselines
    python run_all.py --step determinism
    python run_all.py --step figures
    python run_all.py --step thesis
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"
SRC = ROOT / "src"


def run(cmd: list[str], cwd: Path | None = None) -> int:
    print(f"[run] {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=str(cwd or ROOT))
    return result.returncode


def step_install() -> int:
    """Install the veripen package in editable mode."""
    return run([sys.executable, "-m", "pip", "install", "-e", "."])


def step_check() -> int:
    """Verify the package imports and CLI works."""
    rc = run([sys.executable, "-m", "veripen", "--version"])
    if rc != 0:
        return rc
    return run([sys.executable, "-m", "veripen", "info"])


def step_mock() -> int:
    """Run a mock-target experiment (no Docker required)."""
    return run([sys.executable, "-m", "veripen", "run", "--config", "configs\\demo.yaml", "--target", "mock"])


def step_baselines() -> int:
    """Run verification baselines (canary vs LLM-judge)."""
    return run([sys.executable, str(SCRIPTS / "verification_baselines.py")])


def step_determinism() -> int:
    """Run determinism check across repeated invocations."""
    return run([sys.executable, str(SCRIPTS / "determinism_check.py")])


def step_figures() -> int:
    """Generate thesis figures."""
    return run([sys.executable, str(SCRIPTS / "make_thesis_figures.py")])


def step_thesis() -> int:
    """Build the LaTeX thesis (requires LaTeX toolchain)."""
    return run(["bash", str(SCRIPTS / "build_thesis.sh")], cwd=ROOT / "thesis")


STEPS = {
    "install": step_install,
    "check": step_check,
    "mock": step_mock,
    "baselines": step_baselines,
    "determism": step_determinism,
    "figures": step_figures,
    "thesis": step_thesis,
}


def step_all() -> int:
    """Run the full pipeline in order."""
    order = ["install", "check", "mock", "baselines", "determism", "figures"]
    for name in order:
        print(f"\n{'='*60}\nSTEP: {name}\n{'='*60}")
        rc = STEPS[name]()
        if rc != 0:
            print(f"\n[FAIL] Step '{name}' exited with code {rc}. Stopping.")
            return rc
    print("\n[OK] All pipeline steps completed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="VeriPen master runner")
    parser.add_argument(
        "--step",
        choices=list(STEPS.keys()) + ["all"],
        default="all",
        help="Which pipeline step to run (default: all)",
    )
    args = parser.parse_args()

    if args.step == "all":
        return step_all()
    return STEPS[args.step]()


if __name__ == "__main__":
    sys.exit(main())