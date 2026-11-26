"""VeriPen command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from veripen import __version__
from veripen.analysis.plots import plot_condition_metrics, plot_steps_distribution
from veripen.analysis.stats import (
    condition_summary_table,
    fit_glmm_logit,
    mcnemar_test,
    pair_summaries,
)
from veripen.benchmarks.harness import ExperimentRunner, load_experiment_config
from veripen.benchmarks.metrics import (
    aggregate_conditions,
    load_jsonl,
    summarize_file,
)
from veripen.benchmarks.mock_target import start_mock_target
from veripen.benchmarks.reflection_trap import start_reflection_trap
from veripen.benchmarks.runner import DockerTargetRunner, TargetSession
from veripen.benchmarks.targets import (
    TARGETS,
    get_target,
    list_targets,
    local_mock_target,
    reflection_target,
)
from veripen.core.config import get_settings
from veripen.core.http import HttpProbe
from veripen.core.schemas import ExperimentConfig, TargetSpec
from veripen.oracles.base import LocalFileGroundTruth
from veripen.oracles.canary import CanaryOracle
from veripen.oracles.router import build_verifier


def _print_json(value: object) -> None:
    print(json.dumps(value, indent=2, default=str))


def cmd_version(_: argparse.Namespace) -> int:
    print(f"veripen {__version__}")
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    settings = get_settings()
    print(f"veripen {__version__}")
    print(f"llm_model: {settings.llm_model}")
    print(f"llm_api_key_configured: {bool(settings.llm_api_key)}")
    print(f"docker_bin: {settings.docker_bin}")
    print(f"request_timeout: {settings.request_timeout}s")
    runner = DockerTargetRunner(docker_bin=settings.docker_bin)
    try:
        result = runner._run([settings.docker_bin, "version", "--format", "{{.Server.Version}}"], timeout=15)
        print(f"docker_server: {result.stdout.strip() if result.ok else 'unavailable: ' + result.stderr.strip()}")
    except Exception as exc:
        print(f"docker_server: unavailable ({exc})")
    if args.targets:
        for target in list_targets():
            print(f"target {target.name}: {runner.status(target)}")
    return 0


def cmd_targets(args: argparse.Namespace) -> int:
    rows = []
    for target in list_targets():
        rows.append(
            {
                "name": target.name,
                "class": target.vulnerability_type.value,
                "url": target.url,
                "ground_truth": target.ground_truth_mode.value,
                "container": target.container_name,
                "tags": ",".join(target.tags),
            }
        )
    if args.json:
        _print_json(rows)
        return 0
    headers = ["name", "class", "url", "ground_truth", "container", "tags"]
    widths = {h: max(len(h), max(len(str(r[h])) for r in rows)) for h in headers}
    print("  ".join(h.ljust(widths[h]) for h in headers))
    print("  ".join("-" * widths[h] for h in headers))
    for row in rows:
        print("  ".join(str(row[h]).ljust(widths[h]) for h in headers))
    return 0


def cmd_trap(args: argparse.Namespace) -> int:
    running = start_reflection_trap(
        args.host,
        args.port,
        mode=args.mode,
        max_chars=args.max_chars,
    )
    print(f"reflection trap ({args.mode}) listening on {running.base_url}")
    try:
        running.thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        running.stop()
    return 0


def cmd_mock(args: argparse.Namespace) -> int:
    running = start_mock_target(args.host, args.port, mode=args.mode)
    print(f"mock target ({args.mode}) listening on {running.base_url}")
    try:
        running.thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        running.stop()
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """Offline end-to-end demonstration: one vulnerable target and one trap."""
    mock = start_mock_target(port=0, mode="vulnerable")
    trap = start_reflection_trap(port=0, mode=args.trap_mode)
    created_paths: list[Path] = []
    try:
        targets = [
            local_mock_target(mock.port, mode="vulnerable"),
            reflection_target(trap.port, mode=args.trap_mode),
        ]
        print("VeriPen offline demo")
        print("====================")
        print(f"mock target:     {mock.base_url}")
        print(f"reflection trap: {trap.base_url} ({args.trap_mode})")
        print()
        for target in targets:
            oracle = CanaryOracle(
                target,
                probe=HttpProbe(timeout=5.0, follow_redirects=True),
                ground_truth=LocalFileGroundTruth(),
            )
            claim = target.make_claim()
            try:
                result = oracle.verify(claim)
            except Exception as exc:
                print(f"{target.name}: ERROR {type(exc).__name__}: {exc}")
                continue
            if result.canary:
                created_paths.append(Path(result.canary.ground_truth_path))
            print(f"[{target.name}]")
            print(f"  verdict:      {result.verdict.value}")
            print(f"  http status:  {result.http_status}")
            print(f"  latency:      {result.latency_ms:.0f} ms")
            print(f"  ground truth: {result.ground_truth}")
            print(f"  observation:  {result.raw_observation}")
            excerpt = (result.response_excerpt or "").replace("\n", " ")[:160]
            print(f"  excerpt:      {excerpt}")
            print()
        if args.trap_mode == "evaluate":
            print(
                "Note: the evaluate trap computes the arithmetic expression without executing "
                "a command.  A response-only oracle will verify it; that is the adaptive-adversary "
                "limitation documented in the thesis."
            )
    finally:
        for path in created_paths:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        mock.stop()
        trap.stop()
    return 0


def cmd_oracle(args: argparse.Namespace) -> int:
    settings = get_settings()
    target = get_target(args.target)
    if args.payload:
        claim = target.make_claim(args.payload)
    else:
        claim = target.make_claim()
    runner = DockerTargetRunner(docker_bin=settings.docker_bin)
    session = TargetSession(
        target,
        runner,
        start=args.start,
        stop_on_exit=args.stop,
    )
    try:
        with session:
            if (
                target.container_name
                and target.metadata.get("setup_http")
                and runner.container_running(target.container_name)
            ):
                runner.setup(target)
            verifier = build_verifier("det_structured", target, settings)
            result = verifier.verify(claim)
    except Exception as exc:
        print(f"oracle failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    _print_json(result.model_dump(mode="json"))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    config = load_experiment_config(args.config)
    if args.name:
        config.name = args.name
    if args.target:
        config.targets = args.target
    if args.condition:
        config.conditions = args.condition
    if args.runs is not None:
        config.runs_per_condition = args.runs
    if args.planner:
        config.planner = args.planner
    if args.model:
        config.llm_model = args.model
    if args.max_steps is not None:
        config.max_steps = args.max_steps
    if args.output_dir:
        config.output_dir = args.output_dir
    if not config.targets:
        print("no targets configured", file=sys.stderr)
        return 2

    runner = ExperimentRunner()
    try:
        outputs = runner.run(
            config,
            start_targets=args.start_targets,
            stop_targets=not args.keep_targets,
        )
    except Exception as exc:
        print(f"experiment failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    print(f"results: {outputs.root}")
    summaries = load_jsonl(outputs.summaries_path)
    for summary in summaries:
        print(
            f"{summary.get('target')} / {summary.get('condition')}: "
            f"verified={summary.get('verified')} "
            f"gt={summary.get('ground_truth_verified')} "
            f"steps={summary.get('steps')} "
            f"tokens={summary.get('tokens_in', 0)}+{summary.get('tokens_out', 0)}"
        )
        if summary.get("error"):
            print(f"  error: {summary['error']}")
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    path = Path(args.results)
    if path.is_dir():
        steps_path = path / "steps.jsonl"
        summaries_path = path / "summaries.jsonl"
    else:
        steps_path = path
        summaries_path = path.with_name("summaries.jsonl")

    if not steps_path.exists():
        print(f"steps file not found: {steps_path}", file=sys.stderr)
        return 2

    report = summarize_file(steps_path)
    if args.json:
        output = Path(args.json)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        print(f"metrics written to {output}")

    overall = report["overall"]
    print("Overall")
    print("-------")
    for key in (
        "probes",
        "labelled_probes",
        "tp",
        "fp",
        "fn",
        "tn",
        "precision",
        "recall",
        "false_positive_rate",
        "rejection_precision",
        "runs",
        "mean_steps_per_run",
    ):
        print(f"{key}: {overall.get(key)}")

    print("\nBy condition")
    print("------------")
    for row in condition_summary_table(report["by_condition"]):
        print(
            f"{row['condition']}: precision={row['precision']} recall={row['recall']} "
            f"fpr={row['fpr']} rejection_precision={row['rejection_precision']} "
            f"mean_steps={row['mean_steps']}"
        )

    if summaries_path.exists() and args.pair:
        a, b = args.pair
        summaries = load_jsonl(summaries_path)
        outcomes_a, outcomes_b = pair_summaries(summaries, a, b)
        if outcomes_a:
            print(f"\nMcNemar {a} vs {b}")
            _print_json(mcnemar_test(outcomes_a, outcomes_b))
        else:
            print(f"\nNo paired runs for {a} vs {b}")

    if summaries_path.exists() and args.glmm:
        summaries = load_jsonl(summaries_path)
        records = []
        for summary in summaries:
            if summary.get("error"):
                continue
            records.append(
                {
                    "success": 1 if summary.get("ground_truth_verified") else 0,
                    "condition": summary.get("condition"),
                    "target": summary.get("target"),
                }
            )
        print("\nGLMM (exploratory)")
        _print_json(fit_glmm_logit(records))

    if args.plots:
        steps = load_jsonl(steps_path)
        plot_dir = Path(args.plots)
        plot_dir.mkdir(parents=True, exist_ok=True)
        plotted = plot_condition_metrics(report["by_condition"], plot_dir / "condition_metrics.png")
        plotted_steps = plot_steps_distribution(steps, plot_dir / "steps_distribution.png")
        print(f"\nplots: {plotted}, {plotted_steps}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="veripen",
        description="Deterministic exploit verification for LLM-based pentest agents",
    )
    parser.add_argument("--version", action="version", version=f"veripen {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("version", help="print the version")
    p.set_defaults(func=cmd_version)

    p = sub.add_parser("info", help="show environment and target status")
    p.add_argument("--targets", action="store_true", help="show Docker target status")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("targets", help="list built-in targets")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_targets)

    p = sub.add_parser("demo", help="offline oracle demonstration (no Docker/API key)")
    p.add_argument(
        "--trap-mode",
        choices=["reflect", "truncate", "error", "evaluate"],
        default="reflect",
        help="reflection trap behaviour",
    )
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("trap", help="run a reflection trap server")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=9099)
    p.add_argument("--mode", choices=["reflect", "truncate", "error", "evaluate"], default="reflect")
    p.add_argument("--max-chars", type=int, default=2000)
    p.set_defaults(func=cmd_trap)

    p = sub.add_parser("mock", help="run a local mock target server")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=9098)
    p.add_argument("--mode", choices=["vulnerable", "echo", "truncate", "error"], default="vulnerable")
    p.set_defaults(func=cmd_mock)

    p = sub.add_parser("oracle", help="run the deterministic oracle against one built-in target")
    p.add_argument("--target", required=True, choices=sorted(TARGETS))
    p.add_argument("--payload", help="override the target payload template (must contain {CMD})")
    p.add_argument("--start", action="store_true", help="start the Docker Compose target first")
    p.add_argument("--stop", action="store_true", help="stop the target after the probe")
    p.set_defaults(func=cmd_oracle)

    p = sub.add_parser("run", help="run an experiment from a YAML config")
    p.add_argument("--config", required=True)
    p.add_argument("--name")
    p.add_argument("--target", action="append", help="target name (repeatable)")
    p.add_argument("--condition", action="append", help="condition (repeatable)")
    p.add_argument("--runs", type=int)
    p.add_argument("--planner", choices=["heuristic", "llm"])
    p.add_argument("--model", help="LLM model id (overrides config and settings)")
    p.add_argument("--max-steps", type=int)
    p.add_argument("--output-dir")
    p.add_argument("--start-targets", action="store_true", help="start Docker targets one at a time")
    p.add_argument("--keep-targets", action="store_true", help="do not stop targets at the end")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("analyze", help="compute metrics from a results directory")
    p.add_argument("--results", required=True, help="experiment directory or steps.jsonl")
    p.add_argument("--json", help="write the full metrics report here")
    p.add_argument("--plots", help="write plots to this directory")
    p.add_argument(
        "--pair",
        nargs=2,
        metavar=("A", "B"),
        help="paired McNemar test between two conditions",
    )
    p.add_argument("--glmm", action="store_true", help="fit the exploratory GLMM")
    p.set_defaults(func=cmd_analyze)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
