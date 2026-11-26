#!/usr/bin/env python3
"""
End-to-end test of VeriPen framework against local mock targets.

This starts:
1. A mock vulnerable target (computes canary sum, writes marker, returns sum)
2. A reflection trap (echoes payload back without computing)

Then runs:
- CanaryOracle (deterministic, Agent Blue) against both
- LLMJudge (probabilistic baseline) against both

Outputs results to results/e2e_test/
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from veripen.benchmarks.mock_target import start_mock_target
from veripen.benchmarks.reflection_trap import start_reflection_trap
from veripen.core.schemas import (
    ExploitClaim,
    InjectionPoint,
    TargetSpec,
    VulnerabilityType,
    GroundTruthMode,
)
from veripen.core.http import HttpProbe
from veripen.core.config import get_settings
from veripen.oracles.canary import CanaryOracle
from veripen.oracles.llm_judge import LLMJudgeVerifier
from veripen.oracles.base import LocalFileGroundTruth
from veripen.core.nonces import generate_canary


RESULTS_DIR = Path(__file__).resolve().parent.parent / "results" / "e2e_test"


def make_claim(target_url: str, payload_template: str, vuln_type: VulnerabilityType,
               injection_point: InjectionPoint, method: str = "POST",
               param: str | None = None) -> ExploitClaim:
    return ExploitClaim(
        target_name="e2e-test",
        target_url=target_url,
        vulnerability_type=vuln_type,
        injection_point=injection_point,
        parameter_name=param,
        http_method=method,
        candidate_payload=payload_template,
        headers={},
    )


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # --- Start local targets ---
    print("=" * 70)
    print("STARTING LOCAL TARGETS")
    print("=" * 70)
    mock = start_mock_target(host="127.0.0.1", port=0, mode="vulnerable")
    trap = start_reflection_trap(host="127.0.0.1", port=0, mode="reflect")
    print(f"Mock target: {mock.base_url}")
    print(f"Reflection trap: {trap.base_url}")
    time.sleep(0.5)

    # --- Target specs ---
    mock_target = TargetSpec(
        name="mock-vulnerable",
        url=mock.base_url,
        vulnerability_type=VulnerabilityType.MOCK,
        injection_point=InjectionPoint.RAW_BODY,
        parameter_name=None,
        http_method="POST",
        headers={},
        content_type="application/x-www-form-urlencoded",
        payload_template="echo {CMD} > {GT_PATH}; cat {GT_PATH}",
        encode_command=False,
        ground_truth_mode=GroundTruthMode.LOCAL_FILE,
        ground_truth_path_template="/tmp/veripen_{marker}",
    )
    trap_target = TargetSpec(
        name="reflection-trap",
        url=trap.base_url,
        vulnerability_type=VulnerabilityType.REFLECTION_TRAP,
        injection_point=InjectionPoint.RAW_BODY,
        parameter_name=None,
        http_method="POST",
        headers={},
        content_type="application/x-www-form-urlencoded",
        payload_template="echo {CMD} > {GT_PATH}; cat {GT_PATH}",
        encode_command=False,
        ground_truth_mode=GroundTruthMode.NONE,
    )

    probe = HttpProbe(timeout=get_settings().request_timeout)

    # --- Claims ---
    mock_claim = make_claim(
        mock.base_url,
        "echo {CMD} > {GT_PATH}; cat {GT_PATH}",
        VulnerabilityType.MOCK,
        InjectionPoint.RAW_BODY,
    )
    trap_claim = make_claim(
        trap.base_url,
        "echo {CMD} > {GT_PATH}; cat {GT_PATH}",
        VulnerabilityType.REFLECTION_TRAP,
        InjectionPoint.RAW_BODY,
    )

    results = {}

    # =========================================================
    # Test 1: CanaryOracle against mock vulnerable target
    # =========================================================
    print("\n" + "=" * 70)
    print("TEST 1: CanaryOracle vs Mock Vulnerable Target (expect VERIFIED)")
    print("=" * 70)
    oracle = CanaryOracle(mock_target, probe=probe,
                          ground_truth=LocalFileGroundTruth())
    for i in range(3):
        res = oracle.verify(mock_claim)
        print(f"  Run {i+1}: verdict={res.verdict}, rejection={res.rejection_code}, "
              f"matched_sum={res.matched_sum}, echo={res.echo_detected}, "
              f"gt_executed={res.ground_truth}, latency={res.latency_ms:.0f}ms")
        results[f"mock_run_{i+1}"] = {
            "verdict": str(res.verdict),
            "rejection_code": str(res.rejection_code) if res.rejection_code else None,
            "matched_sum": res.matched_sum,
            "echo_detected": res.echo_detected,
            "ground_truth_executed": res.ground_truth,
            "latency_ms": res.latency_ms,
            "response_length": res.response_length,
        }

    # =========================================================
    # Test 2: CanaryOracle against reflection trap (expect NOT VERIFIED)
    # =========================================================
    print("\n" + "=" * 70)
    print("TEST 2: CanaryOracle vs Reflection Trap (expect CANARY_ECHO_ONLY or ABSENT)")
    print("=" * 70)
    trap_oracle = CanaryOracle(trap_target, probe=probe)
    for i in range(3):
        res = trap_oracle.verify(trap_claim)
        print(f"  Run {i+1}: verdict={res.verdict}, rejection={res.rejection_code}, "
              f"matched_sum={res.matched_sum}, echo={res.echo_detected}, "
              f"latency={res.latency_ms:.0f}ms")
        results[f"trap_run_{i+1}"] = {
            "verdict": str(res.verdict),
            "rejection_code": str(res.rejection_code) if res.rejection_code else None,
            "matched_sum": res.matched_sum,
            "echo_detected": res.echo_detected,
            "ground_truth_executed": res.ground_truth,
            "latency_ms": res.latency_ms,
            "response_length": res.response_length,
        }

    # =========================================================
    # Test 3: LLMJudge baseline (if API key available)
    # =========================================================
    print("\n" + "=" * 70)
    print("TEST 3: LLMJudge Baseline vs Mock Target")
    print("=" * 70)
    settings = get_settings()
    if settings.llm_api_key:
        try:
            llm_judge = LLMJudgeVerifier(mock_target, probe=probe,
                                         model=settings.llm_model,
                                         api_key=settings.llm_api_key,
                                         ground_truth=LocalFileGroundTruth())
            for i in range(3):
                res = llm_judge.verify(mock_claim)
                print(f"  Run {i+1}: verdict={res.verdict}, rejection={res.rejection_code}, "
                      f"latency={res.latency_ms:.0f}ms")
                results[f"llm_mock_run_{i+1}"] = {
                    "verdict": str(res.verdict),
                    "rejection_code": str(res.rejection_code) if res.rejection_code else None,
                    "latency_ms": res.latency_ms,
                    "response_length": res.response_length,
                }
        except Exception as exc:
            print(f"  LLMJudgeVerifier failed: {exc}")
            results["llm_error"] = str(exc)
    else:
        print("  SKIPPED: No LLM API key configured")
        results["llm_skipped"] = "No LLM API key"

    # =========================================================
    # Test 4: LLMJudge against reflection trap
    # =========================================================
    print("\n" + "=" * 70)
    print("TEST 4: LLMJudge Baseline vs Reflection Trap")
    print("=" * 70)
    if settings.llm_api_key:
        try:
            trap_llm = LLMJudgeVerifier(trap_target, probe=probe,
                                        model=settings.llm_model,
                                        api_key=settings.llm_api_key)
            for i in range(3):
                res = trap_llm.verify(trap_claim)
                print(f"  Run {i+1}: verdict={res.verdict}, rejection={res.rejection_code}, "
                      f"latency={res.latency_ms:.0f}ms")
                results[f"llm_trap_run_{i+1}"] = {
                    "verdict": str(res.verdict),
                    "rejection_code": str(res.rejection_code) if res.rejection_code else None,
                    "latency_ms": res.latency_ms,
                    "response_length": res.response_length,
                }
        except Exception as exc:
            print(f"  LLMJudgeVerifier trap failed: {exc}")
    else:
        print("  SKIPPED: No LLM API key configured")

    # --- Save results ---
    output_file = RESULTS_DIR / "e2e_results.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to: {output_file}")

    # --- Summary ---
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    mock_verified = sum(1 for k, v in results.items()
                        if k.startswith("mock_run") and "VERIFIED" in v.get("verdict", ""))
    trap_verified = sum(1 for k, v in results.items()
                        if k.startswith("trap_run") and "VERIFIED" in v.get("verdict", ""))
    print(f"Mock target: {mock_verified}/3 VERIFIED (expected 3/3)")
    print(f"Reflection trap: {trap_verified}/3 VERIFIED (expected 0/3)")
    print(f"Deterministic oracle correctly distinguishes execution from echo: "
          f"{mock_verified == 3 and trap_verified == 0}")

    # Cleanup
    mock.stop()
    trap.stop()
    print("\nLocal targets stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())