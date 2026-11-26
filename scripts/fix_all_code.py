#!/usr/bin/env python3
"""Apply all critical fixes to the VeriPen codebase."""
import re

files_fixed = []

def fix_file(path, replacements):
    """Apply multiple (old, new) replacements to a file."""
    global files_fixed
    with open(path, "r") as f:
        c = f.read()
    
    for old, new in replacements:
        if old in c:
            c = c.replace(old, new)
        else:
            print(f"  SKIP: {path} - old text not found:\n    {old[:80]}...")
            return False
    
    with open(path, "w") as f:
        f.write(c)
    files_fixed.append(path)
    print(f"  FIXED: {path}")
    return True

print("=" * 60)
print("Fixing source code files...")
print("=" * 60)

# 1. Fix harness.py - move ground truth check into harness, pass NoGroundTruth to verifier
fix_file("/mnt/c/veripen/src/veripen/benchmarks/harness.py", [
    (
        """from veripen.core.config import Settings, get_settings
from veripen.core.errors import PlannerError, TargetError
from veripen.core.schemas import (""",
        """from veripen.core.config import Settings, get_settings
from veripen.core.errors import PlannerError, TargetError
from veripen.core.schemas import (
    ConditionSpec,
    ExperimentConfig,
    Feedback,
    OracleResult,
    RunStep,
    RunSummary,
    TargetSpec,
    Verdict,
)
from veripen.oracles.base import NoGroundTruth, build_ground_truth
from veripen.oracles.router import build_verifier"""),
    (
        """        spec = ConditionSpec.parse(condition)
        run_id = f"{config.name}-{target.name}-{condition}-{run_index:03d}-{uuid.uuid4().hex[:8]}"
        started = datetime.now(timezone.utc)
        start_monotonic = time.perf_counter()
        planner = self._build_planner(config, target)
        verifier = build_verifier(
            condition,
            target,
            self.settings,
            include_canary_in_judge=config.include_canary_in_judge,
            model=config.llm_model,
        )""",
        """        spec = ConditionSpec.parse(condition)
        run_id = f"{config.name}-{target.name}-{condition}-{run_index:03d}-{uuid.uuid4().hex[:8]}"
        started = datetime.now(timezone.utc)
        start_monotonic = time.perf_counter()
        planner = self._build_planner(config, target)
        ground_truth_checker = build_ground_truth(target, docker_bin=self.settings.docker_bin)
        verifier = build_verifier(
            condition,
            target,
            self.settings,
            include_canary_in_judge=config.include_canary_in_judge,
            model=config.llm_model,
            ground_truth=NoGroundTruth(),
        )"""),
    (
        """            try:
                result = verifier.verify(claim)
            except Exception as exc:  # pragma: no cover - defensive
                error = f"verifier exception: {type(exc).__name__}: {exc}"
                break

            # Independent ground-truth check: the harness (not the oracle)
            # checks the marker file after the verifier returns its verdict.
            gt_result = verifier.ground_truth.check(canary, claim)
            result.ground_truth = gt_result.executed
            result.ground_truth_detail = gt_result.detail

            results.append(result)""",
        """            try:
                result = verifier.verify(claim)
            except Exception as exc:  # pragma: no cover - defensive
                error = f"verifier exception: {type(exc).__name__}: {exc}"
                break

            # Independent ground-truth evaluation: the harness checks execution
            # separately after the verifier returns its verdict.
            canary = result.canary
            if canary is None:
                gt_result = GroundTruthResult.unchecked(
                    "Verifier returned no canary; ground truth was not checked."
                )
            else:
                gt_result = ground_truth_checker.check(canary, claim)
            result.ground_truth = gt_result.executed
            result.ground_truth_detail = gt_result.detail

            results.append(result)"""),
])

# 2. Fix router.py - use NoGroundTruth() instead of build_ground_truth()
fix_file("/mnt/c/veripen/src/veripen/oracles/router.py", [
    (
        """    gt = ground_truth or build_ground_truth(target, docker_bin=settings.docker_bin)""",
        """    gt = ground_truth or NoGroundTruth()"""),
])

# 3. Fix llm_judge.py - remove ground_truth.check call
fix_file("/mnt/c/veripen/src/veripen/oracles/llm_judge.py", [
    (
        """        verified = str(parsed["verdict"]).upper() == "VERIFIED"
        confidence = parsed.get("confidence")
        reason = str(parsed.get("reason", ""))
        ground_truth = self.ground_truth.check(canary, claim)

        return OracleResult(
            verdict=Verdict.VERIFIED if verified else Verdict.CANARY_ABSENT,
            oracle_name=self.name,
            rejection_code=None if verified else RejectionCode.LLM_REJECTED,
            recommended_action=RecommendedAction.STOP if verified else RecommendedAction.BACKTRACK_BRANCH,
            canary=canary,
            response_hash=response.response_hash,
            response_length=response.content_length,
            http_status=response.status_code,
            latency_ms=response.elapsed_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            matched_sum=False,
            echo_detected=False,
            ground_truth=ground_truth.executed,
            ground_truth_detail=ground_truth.detail,
            raw_observation=f"LLM judge: {reason} (confidence={confidence})",
            response_excerpt=(response.text or "")[:600],
            metadata={
                "target": self.target.name,
                "llm_verdict": parsed.get("verdict"),
                "llm_confidence": confidence,
                "llm_reason": reason,
                "include_canary": self.include_canary,
                "model": self.model,
                "deterministic_sum_match": rendered.expected_sum in (response.text or ""),
                "deterministic_echo_detected": any(
                    marker and marker in (response.text or "")
                    for marker in rendered.echo_markers
                ),
            },
        )""",
        """        verified = str(parsed["verdict"]).upper() == "VERIFIED"
        confidence = parsed.get("confidence")
        reason = str(parsed.get("reason", ""))

        return OracleResult(
            verdict=Verdict.VERIFIED if verified else Verdict.CANARY_ABSENT,
            oracle_name=self.name,
            rejection_code=None if verified else RejectionCode.LLM_REJECTED,
            recommended_action=RecommendedAction.STOP if verified else RecommendedAction.BACKTRACK_BRANCH,
            canary=canary,
            response_hash=response.response_hash,
            response_length=response.content_length,
            http_status=response.status_code,
            latency_ms=response.elapsed_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            matched_sum=False,
            echo_detected=False,
            ground_truth=None,
            ground_truth_detail=None,
            raw_observation=f"LLM judge: {reason} (confidence={confidence})",
            response_excerpt=(response.text or "")[:600],
            metadata={
                "target": self.target.name,
                "llm_verdict": parsed.get("verdict"),
                "llm_confidence": confidence,
                "llm_reason": reason,
                "include_canary": self.include_canary,
                "model": self.model,
                "deterministic_sum_match": rendered.expected_sum in (response.text or ""),
                "deterministic_echo_detected": any(
                    marker and marker in (response.text or "")
                    for marker in rendered.echo_markers
                ),
            },
        )"""),
])

# 4. Fix config.py - enable TLS by default
fix_file("/mnt/c/veripen/src/veripen/core/config.py", [
    (
        """    verify_tls: bool = False""",
        """    verify_tls: bool = True"""),
])

# 5. Fix canary.py - enforce response scan limit
fix_file("/mnt/c/veripen/src/veripen/oracles/canary.py", [
    (
        """        scan_text = f"{text}\\n{header_text}" if header_text else text
        matched = rendered.expected_sum in scan_text""",
        """        scan_text = f"{header_text}\\n{text}" if header_text else text
        scan_text = scan_text[:self.max_response_chars]
        matched = rendered.expected_sum in scan_text"""),
    (
        """        matched_in_headers = (
            matched and rendered.expected_sum not in text and rendered.expected_sum in header_text
        )""",
        """        matched_in_headers = (
            matched
            and rendered.expected_sum not in text
            and rendered.expected_sum in header_text[: self.max_response_chars]
        )"""),
])

# 6. Fix nonces.py - correct triangular distribution comment
fix_file("/mnt/c/veripen/src/veripen/core/nonces.py", [
    (
        """# 62 bits keeps X, Y, and X+Y inside signed 64-bit arithmetic, which is what
# POSIX shells, PHP, OGNL, and Groovy use in the target images.  A 64-bit sum can
# exceed 2**63-1 and wrap to a negative number, breaking the canary on real
# command-injection sinks.  At 62 bits the sum is always 19 decimal digits and
# the analytical false-positive bound remains ~2.2e-13 for a 1 MB response.""",
        """# Because both nonces are sampled independently and uniformly from the
# upper half of the N-bit range, their sum follows a triangular distribution.
# Let n = 2**(N-1). The maximum point probability is 1/n = 2**-(N-1),
# attained at the middle of the sum support:
#     S_mode = 3 * 2**(N-1) - 1
# For N=62, the maximum point probability is 2**-61.
# By a union bound, the per-probe accidental-match probability is at most
# L * 2**-61, approximately 4.34e-13 for L=10**6 candidate positions."""),
])

print()
print("=" * 60)
print(f"Fixed {len(files_fixed)} files:")
for f in files_fixed:
    print(f"  {f}")
print("=" * 60)
