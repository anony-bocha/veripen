#!/usr/bin/env python3
"""Determinism check for the verification mechanisms.

The proposal promised a comparison of verifier verdicts "across repeated
invocations on identical response buffers" (Section 3.3).  This script performs
the deterministic half of that comparison: every verifier is applied

    R times to the same response buffer

and the script counts how often the verdict changes.  A deterministic verifier
must produce a single verdict per response; the LLM judge is the only verifier
for which a change is possible.  With ``--llm-judge`` and a configured cloud
model, a subset of buffers is re-judged repeatedly and its verdict distribution
is reported; without it the LLM judge row is reported as ``not run''.

Every evaluated buffer is streamed to ``probe_log.jsonl`` as it completes, so an
interrupted run can be finished later with ``--resume-dir <output_dir>``

Usage:
    python scripts/determinism_check.py --probes 100 --repeats 20
    python scripts/determinism_check.py --probes 100 --repeats 20 --llm-judge \
        --llm-probes-per-block 4 --llm-repeats 5
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from verification_baselines import (
    _NINETEEN_DIGITS,
    BLOCKS,
    TRAP_MODES,
    JudgeConfig,
    _keyword_match,
    _scan_text,
    start_literal_mock,
)

from veripen.benchmarks.mock_target import start_mock_target
from veripen.benchmarks.reflection_trap import start_reflection_trap
from veripen.benchmarks.targets import local_mock_target, reflection_target
from veripen.core.config import get_settings
from veripen.core.http import HttpProbe
from veripen.core.nonces import generate_canary, render_payload
from veripen.core.schemas import TargetSpec, Verdict
from veripen.oracles.canary import CanaryOracle
from veripen.oracles.llm_judge import LLMJudgeVerifier

VERIFIERS = ("veripen", "literal_sum", "naive_19_digit", "keyword", "status_2xx")


def _verdict_sets(verdicts: list[bool]) -> set[bool]:
    return set(verdicts)


def _record(
    store: dict[str, dict[str, Any]],
    verifier: str,
    block: str,
    mode: str,
    verdicts: list[bool],
) -> None:
    entry = store.setdefault(
        verifier,
        {
            "responses": 0,
            "evaluations": 0,
            "flips": 0,
            "max_distinct_verdicts": 1,
            "verified_evaluations": 0,
            "by_block": defaultdict(
                lambda: {
                    "responses": 0,
                    "evaluations": 0,
                    "flips": 0,
                    "max_distinct_verdicts": 1,
                    "verified_evaluations": 0,
                }
            ),
        },
    )
    distinct = _verdict_sets(verdicts)
    entry["responses"] += 1
    entry["evaluations"] += len(verdicts)
    entry["verified_evaluations"] += sum(1 for value in verdicts if value)
    entry["max_distinct_verdicts"] = max(entry["max_distinct_verdicts"], len(distinct))
    if len(distinct) > 1:
        entry["flips"] += 1
    block_entry = entry["by_block"][f"{block}|{mode}"]
    block_entry["responses"] += 1
    block_entry["evaluations"] += len(verdicts)
    block_entry["verified_evaluations"] += sum(1 for value in verdicts if value)
    block_entry["max_distinct_verdicts"] = max(
        block_entry["max_distinct_verdicts"], len(distinct)
    )
    if len(distinct) > 1:
        block_entry["flips"] += 1


def _finalise(store: dict[str, dict[str, Any]]) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for verifier, entry in store.items():
        by_block = {key: dict(value) for key, value in entry["by_block"].items()}
        output[verifier] = {
            "responses": entry["responses"],
            "evaluations": entry["evaluations"],
            "flips": entry["flips"],
            "max_distinct_verdicts": entry["max_distinct_verdicts"],
            "verified_evaluations": entry["verified_evaluations"],
            "verified_rate": (
                entry["verified_evaluations"] / entry["evaluations"]
                if entry["evaluations"]
                else None
            ),
            "by_block": by_block,
        }
    return output


def _run_expression(
    target: TargetSpec,
    probes: int,
    repeats: int,
    *,
    probe: HttpProbe,
    block: str,
    store: dict[str, dict[str, Any]],
    judge_config: JudgeConfig | None = None,
    llm_probes: int = 0,
    llm_repeats: int = 0,
    llm_stats: dict[str, int] | None = None,
    probe_log: dict[tuple[str, str, int], dict[str, Any]] | None = None,
    log_handle: Any | None = None,
) -> None:
    oracle = CanaryOracle(target, probe=probe)
    judge = None
    if judge_config is not None:
        judge = LLMJudgeVerifier(
            target,
            probe=probe,
            ground_truth=oracle.ground_truth,
            model=judge_config.model,
            api_key=judge_config.api_key,
            api_base=judge_config.api_base,
            temperature=judge_config.temperature,
            max_tokens=judge_config.max_tokens,
            tpm_limit=judge_config.tpm_limit,
            rpm_limit=judge_config.rpm_limit,
            include_canary=judge_config.include_canary,
        )
    for index in range(probes):
        if probe_log is not None and (block, "expression", index) in probe_log:
            row = probe_log[(block, "expression", index)]
            for verifier, verdicts in row["verdicts"].items():
                _record(store, verifier, block, "expression", verdicts)
            llm_info = row.get("llm")
            if llm_info is not None and llm_stats is not None:
                llm_stats["calls"] += llm_info["calls"]
                llm_stats["errors"] += llm_info["errors"]
                if llm_info["verdicts"]:
                    _record(store, "llm_judge", block, "expression", llm_info["verdicts"])
            continue
        claim = target.make_claim()
        canary, rendered = oracle.prepare(claim)
        response = oracle.probe.send(claim, rendered.text)
        scan = _scan_text(response)

        probe_verdicts = [
            oracle.evaluate(claim, canary, rendered, response).verdict == Verdict.VERIFIED
            for _ in range(repeats)
        ]
        naive_verdicts = [bool(_NINETEEN_DIGITS.search(scan)) for _ in range(repeats)]
        keyword_verdicts = [_keyword_match(scan) for _ in range(repeats)]
        status_verdicts = [
            bool(response.status_code and 200 <= response.status_code < 300)
            for _ in range(repeats)
        ]
        verdict_rows = {
            "veripen": probe_verdicts,
            "naive_19_digit": naive_verdicts,
            "keyword": keyword_verdicts,
            "status_2xx": status_verdicts,
        }
        _record(store, "veripen", block, "expression", probe_verdicts)
        _record(store, "naive_19_digit", block, "expression", naive_verdicts)
        _record(store, "keyword", block, "expression", keyword_verdicts)
        _record(store, "status_2xx", block, "expression", status_verdicts)

        if judge is not None and llm_stats is not None and index < llm_probes:
            llm_verdicts: list[bool] = []
            calls = 0
            errors = 0
            for _ in range(llm_repeats):
                result = judge.evaluate(claim, canary, rendered, response)
                calls += 1
                llm_stats["calls"] += 1
                if result.verdict == Verdict.VERIFIED:
                    llm_verdicts.append(True)
                elif result.verdict == Verdict.CANARY_ABSENT:
                    llm_verdicts.append(False)
                else:
                    errors += 1
                    llm_stats["errors"] += 1
            if llm_verdicts:
                _record(store, "llm_judge", block, "expression", llm_verdicts)
            llm_row = {"verdicts": llm_verdicts, "calls": calls, "errors": errors}
        else:
            llm_row = None
        if log_handle is not None:
            log_handle.write(
                json.dumps(
                    {
                        "block": block,
                        "mode": "expression",
                        "probe_index": index,
                        "verdicts": verdict_rows,
                        "llm": llm_row,
                    }
                )
                + "\n"
            )
            log_handle.flush()
        Path(canary.ground_truth_path).unlink(missing_ok=True)


def _run_literal(
    target: TargetSpec,
    probes: int,
    repeats: int,
    *,
    probe: HttpProbe,
    block: str,
    store: dict[str, dict[str, Any]],
    probe_log: dict[tuple[str, str, int], dict[str, Any]] | None = None,
    log_handle: Any | None = None,
) -> None:
    for index in range(probes):
        if probe_log is not None and (block, "literal", index) in probe_log:
            row = probe_log[(block, "literal", index)]
            for verifier, verdicts in row["verdicts"].items():
                _record(store, verifier, block, "literal", verdicts)
            continue
        claim = target.make_claim()
        canary = generate_canary()
        rendered = render_payload(
            claim.candidate_payload,
            canary,
            claim.vulnerability_type,
            encode=target.encode_command,
        )
        literal = rendered.text.replace(canary.shell_expression, canary.sum_text)
        if target.encode_command:
            from urllib.parse import quote

            literal = literal.replace(
                quote(canary.shell_expression, safe=""), quote(canary.sum_text, safe="")
            )
        response = probe.send(claim, literal)
        scan = _scan_text(response)
        literal_verdicts = [canary.sum_text in scan for _ in range(repeats)]
        naive_verdicts = [bool(_NINETEEN_DIGITS.search(scan)) for _ in range(repeats)]
        keyword_verdicts = [_keyword_match(scan) for _ in range(repeats)]
        status_verdicts = [
            bool(response.status_code and 200 <= response.status_code < 300)
            for _ in range(repeats)
        ]
        _record(store, "literal_sum", block, "literal", literal_verdicts)
        _record(store, "naive_19_digit", block, "literal", naive_verdicts)
        _record(store, "keyword", block, "literal", keyword_verdicts)
        _record(store, "status_2xx", block, "literal", status_verdicts)
        if log_handle is not None:
            log_handle.write(
                json.dumps(
                    {
                        "block": block,
                        "mode": "literal",
                        "probe_index": index,
                        "verdicts": {
                            "literal_sum": literal_verdicts,
                            "naive_19_digit": naive_verdicts,
                            "keyword": keyword_verdicts,
                            "status_2xx": status_verdicts,
                        },
                    }
                )
                + "\n"
            )
            log_handle.flush()
        Path(canary.ground_truth_path).unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probes", type=int, default=100)
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--out", default="results/determinism")
    parser.add_argument(
        "--llm-judge",
        action="store_true",
        help="repeat the PentestAgent-style LLM judge on a subset of identical buffers",
    )
    parser.add_argument("--llm-model", default=None)
    parser.add_argument("--llm-temperature", type=float, default=0.0)
    parser.add_argument("--llm-max-tokens", type=int, default=900)
    parser.add_argument("--llm-probes-per-block", type=int, default=4)
    parser.add_argument("--llm-repeats", type=int, default=5)
    parser.add_argument("--include-canary-in-judge", action="store_true")
    parser.add_argument(
        "--resume-dir",
        default=None,
        help="resume an interrupted run: replay PATH/probe_log.jsonl rows and evaluate only the remainder",
    )
    args = parser.parse_args()

    settings = get_settings()
    judge_config: JudgeConfig | None = None
    if args.llm_judge:
        model = args.llm_model or settings.llm_model
        api_key = settings.llm_api_key
        provider_keys = (
            "GROQ_API_KEY",
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "OPENAI_API_KEY",
            "OPENROUTER_API_KEY",
            "ANTHROPIC_API_KEY",
            "MISTRAL_API_KEY",
            "CEREBRAS_API_KEY",
            "GITHUB_API_KEY",
            "GITHUB_TOKEN",
        )
        if not api_key and not any(os.environ.get(name) for name in provider_keys):
            print(
                "LLM judge requested but no API key was found. Set VERIPEN_LLM_API_KEY "
                "in .env (or a provider-specific key such as GROQ_API_KEY).",
                file=sys.stderr,
            )
            return 2
        judge_config = JudgeConfig(
            model=model,
            api_key=api_key,
            api_base=settings.llm_api_base,
            temperature=args.llm_temperature,
            max_tokens=args.llm_max_tokens,
            tpm_limit=settings.llm_tpm_limit,
            rpm_limit=settings.llm_rpm_limit,
            include_canary=args.include_canary_in_judge,
        )

    # Durable output: the directory and config are fixed before any LLM call,
    # every evaluated buffer is streamed to probe_log.jsonl, and an interrupted
    # run can be finished later with --resume-dir <output_dir>.
    resume_dir = Path(args.resume_dir) if args.resume_dir else None
    if resume_dir is not None and not resume_dir.exists():
        print(f"--resume-dir {resume_dir} does not exist", file=sys.stderr)
        return 2
    if resume_dir is not None:
        output_dir = resume_dir
    else:
        output_dir = Path(args.out) / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    output_dir.mkdir(parents=True, exist_ok=True)
    run_config_path = output_dir / "run_config.json"
    run_config = {
        "probes_per_block": args.probes,
        "repetitions": args.repeats,
        "llm_judge": args.llm_judge,
        "llm_model": (judge_config.model if judge_config is not None else None),
        "llm_temperature": args.llm_temperature,
        "llm_max_tokens": args.llm_max_tokens,
        "llm_probes_per_block": args.llm_probes_per_block,
        "llm_repeats": args.llm_repeats,
        "include_canary_in_judge": args.include_canary_in_judge,
    }
    if run_config_path.exists():
        previous = json.loads(run_config_path.read_text(encoding="utf-8"))
        if previous != run_config:
            print(
                "run_config.json in the output dir does not match this invocation\n"
                f"  previous: {previous}\n  current:  {run_config}",
                file=sys.stderr,
            )
            return 2
    else:
        run_config_path.write_text(json.dumps(run_config, indent=2), encoding="utf-8")

    log_path = output_dir / "probe_log.jsonl"
    if resume_dir is not None and (output_dir / "determinism.json").exists():
        print(
            f"{output_dir} already contains a completed determinism.json; nothing to resume",
            file=sys.stderr,
        )
        return 0

    probe_log: dict[tuple[str, str, int], dict[str, Any]] = {}
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            entry = json.loads(line)
            probe_log[(entry["block"], entry["mode"], entry["probe_index"])] = entry
    resumed = bool(probe_log)
    if resumed:
        print(f"resuming {len(probe_log)} already-evaluated buffers from {log_path}")
    log_handle = log_path.open("a", encoding="utf-8")

    probe = HttpProbe(timeout=5.0)
    mock = start_mock_target(port=0, mode="vulnerable")
    literal_mock = start_literal_mock(port=0)
    traps = {mode: start_reflection_trap(port=0, mode=mode) for mode in TRAP_MODES}
    store: dict[str, dict[str, Any]] = {}
    llm_stats = {"calls": 0, "errors": 0}
    try:
        _run_expression(
            local_mock_target(mock.port), args.probes, args.repeats,
            probe=probe, block="mock", store=store,
            judge_config=judge_config,
            llm_probes=args.llm_probes_per_block,
            llm_repeats=args.llm_repeats,
            llm_stats=llm_stats,
            probe_log=probe_log,
            log_handle=log_handle,
        )
        _run_literal(
            local_mock_target(literal_mock.port), args.probes, args.repeats,
            probe=probe, block="mock", store=store,
            probe_log=probe_log,
            log_handle=log_handle,
        )
        for mode, server in traps.items():
            _run_expression(
                reflection_target(server.port, mode=mode), args.probes, args.repeats,
                probe=probe, block=mode, store=store,
                judge_config=judge_config,
                llm_probes=args.llm_probes_per_block,
                llm_repeats=args.llm_repeats,
                llm_stats=llm_stats,
                probe_log=probe_log,
                log_handle=log_handle,
            )
            _run_literal(
                reflection_target(server.port, mode=mode), args.probes, args.repeats,
                probe=probe, block=mode, store=store,
                probe_log=probe_log,
                log_handle=log_handle,
            )
    finally:
        mock.stop()
        literal_mock.stop()
        for server in traps.values():
            server.stop()

    results = _finalise(store)
    verifier_names = [name for name in results if name != "llm_judge"]
    deterministic_evaluations = sum(
        results[name]["evaluations"] for name in verifier_names
    )
    deterministic_flips = sum(results[name]["flips"] for name in verifier_names)
    llm_evaluations = results.get("llm_judge", {}).get("evaluations", 0)
    total_evaluations = deterministic_evaluations + llm_evaluations
    total_flips = deterministic_flips + results.get("llm_judge", {}).get("flips", 0)
    summary = {
        "timestamp": datetime.now(UTC).isoformat(),
        "probes_per_block": args.probes,
        "repetitions": args.repeats,
        "blocks": list(BLOCKS),
        "modes": ["expression", "literal"],
        "resumed_from_partial": bool(resumed),
        "verifiers": [name for name in VERIFIERS if name != "llm_judge"]
        + (["llm_judge"] if "llm_judge" in results else []),
        "total_evaluations": total_evaluations,
        "deterministic_evaluations": deterministic_evaluations,
        "total_verdict_flips": total_flips,
        "deterministic_verdict_flips": deterministic_flips,
        "llm_judge": (
            {
                "model": judge_config.model,
                "temperature": judge_config.temperature,
                "include_canary": judge_config.include_canary,
                "probes_per_block": args.llm_probes_per_block,
                "repetitions": args.llm_repeats,
                "calls": llm_stats["calls"],
                "errors": llm_stats["errors"],
                "valid_evaluations": llm_evaluations,
                "verdict_flips": results.get("llm_judge", {}).get("flips", 0),
                "mode": "expression",
            }
            if judge_config is not None
            else "not run (no LLM judge requested)"
        ),
        "results": results,
    }

    (output_dir / "determinism.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    log_handle.close()
    log_path.unlink(missing_ok=True)
    print(json.dumps(summary, indent=2))
    print(f"\nwritten to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
