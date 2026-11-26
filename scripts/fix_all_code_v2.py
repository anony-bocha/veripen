#!/usr/bin/env python3
"""Apply fixes using line-by-line replacement for exact matching."""

def fix_file_lines(path, line_replacements):
    """Replace specific lines in a file by line number (1-indexed)."""
    with open(path, "r") as f:
        lines = f.readlines()
    
    changes = 0
    for line_num, new_line in line_replacements.items():
        idx = line_num - 1
        if idx < len(lines):
            old = lines[idx]
            if old != new_line + "\n" and old != new_line:
                print(f"  Line {line_num}: changing {old.strip()[:60]!r} -> {new_line[:60]!r}")
                lines[idx] = new_line + "\n"
                changes += 1
            else:
                print(f"  Line {line_num}: already correct")
        else:
            print(f"  Line {line_num}: out of range (file has {len(lines)} lines)")
    
    with open(path, "w") as f:
        f.writelines(lines)
    return changes

print("=" * 60)
print("Fixing source code files (line-based)...")
print("=" * 60)

# 1. Fix harness.py
print("\n[1/6] Fixing harness.py...")
with open("/mnt/c/veripen/src/veripen/benchmarks/harness.py", "r") as f:
    lines = f.readlines()

# Find and add import for NoGroundTruth and build_ground_truth after schemas import
import_section_end = None
for i, line in enumerate(lines):
    if "from veripen.oracles.router import build_verifier" in line:
        import_section_end = i
        break

if import_section_end is not None:
    lines.insert(import_section_end + 1, "from veripen.oracles.base import NoGroundTruth, build_ground_truth\n")
    print("  Added import for NoGroundTruth, build_ground_truth")

# Find run_one function and add ground_truth_checker before verifier creation
for i, line in enumerate(lines):
    if "verifier = build_verifier(" in line and "self.settings" in line:
        # Add ground_truth_checker line before this
        lines.insert(i, "        ground_truth_checker = build_ground_truth(target, docker_bin=self.settings.docker_bin)\n")
        i += 1  # Adjust since we inserted a line
        print("  Added ground_truth_checker creation")
        break

# Pass ground_truth=NoGroundTruth() to build_verifier call
for i, line in enumerate(lines):
    if "model=config.llm_model,\n" in line and i > 120:  # Only in run_one, not _build_planner
        lines.insert(i + 1, "            ground_truth=NoGroundTruth(),\n")
        print("  Added ground_truth=NoGroundTruth() to build_verifier call")
        break

# Find and replace the ground truth check block
old_block = """            # Independent ground-truth check: the harness (not the oracle)
            # checks the marker file after the verifier returns its verdict.
            gt_result = verifier.ground_truth.check(canary, claim)
            result.ground_truth = gt_result.executed
            result.ground_truth_detail = gt_result.detail"""

new_block = """            # Independent ground-truth evaluation: the harness checks execution
            # separately after the verifier returns its verdict.
            canary = result.canary
            if canary is None:
                gt_result = GroundTruthResult.unchecked(
                    "Verifier returned no canary; ground truth was not checked."
                )
            else:
                gt_result = ground_truth_checker.check(canary, claim)
            result.ground_truth = gt_result.executed
            result.ground_truth_detail = gt_result.detail"""

full_text = "".join(lines)
if old_block in full_text:
    full_text = full_text.replace(old_block, new_block)
    print("  Replaced ground-truth check block")
else:
    print("  WARNING: old ground-truth block not found")
    # Show what's around line 153-157
    for i in range(150, 160):
        print(f"    {i+1}: {lines[i].rstrip()}")

with open("/mnt/c/veripen/src/veripen/benchmarks/harness.py", "w") as f:
    f.write(full_text)
print("  harness.py FIXED")

# 2. Fix router.py
print("\n[2/6] Fixing router.py...")
with open("/mnt/c/veripen/src/veripen/oracles/router.py", "r") as f:
    c = f.read()

old = "    gt = ground_truth or build_ground_truth(target, docker_bin=settings.docker_bin)"
new = "    gt = ground_truth or NoGroundTruth()"
if old in c:
    c = c.replace(old, new)
    with open("/mnt/c/veripen/src/veripen/oracles/router.py", "w") as f:
        f.write(c)
    print("  router.py FIXED")
else:
    print("  SKIP: old text not found")

# 3. Fix llm_judge.py
print("\n[3/6] Fixing llm_judge.py...")
with open("/mnt/c/veripen/src/veripen/oracles/llm_judge.py", "r") as f:
    c = f.read()

old = """        verified = str(parsed["verdict"]).upper() == "VERIFIED"
        confidence = parsed.get("confidence")
        reason = str(parsed.get("reason", ""))
        ground_truth = self.ground_truth.check(canary, claim)

        return OracleResult("""
new = """        verified = str(parsed["verdict"]).upper() == "VERIFIED"
        confidence = parsed.get("confidence")
        reason = str(parsed.get("reason", ""))

        return OracleResult("""

if old in c:
    c = c.replace(old, new)
    # Also remove ground_truth lines from OracleResult
    old2 = """            ground_truth=ground_truth.executed,
            ground_truth_detail=ground_truth.detail,
            raw_observation="""
    new2 = """            ground_truth=None,
            ground_truth_detail=None,
            raw_observation="""
    if old2 in c:
        c = c.replace(old2, new2)
    with open("/mnt/c/veripen/src/veripen/oracles/llm_judge.py", "w") as f:
        f.write(c)
    print("  llm_judge.py FIXED")
else:
    print("  SKIP: old text not found")

print()
print("All source fixes complete.")
