#!/usr/bin/env python3
"""Verification-mechanism baselines on the local control corpus.

This experiment holds the *responses* and the *ground truth* fixed and varies
only the verifier.  It answers the examiner's question: on the same benchmark,
what do appearance-based verifiers do compared with VeriPen?

Five blocks are probed 100 times each:

  mock      - executes the injected command and writes a marker (positive)
  reflect   - echoes the request (negative)
  truncate  - echoes a prefix (negative)
  error     - returns a 500 page containing ``uid=0(root)`` (negative)
  evaluate  - evaluates the arithmetic expression without executing (adaptive)

Two payload modes are used:

  expression - the VeriPen payload, containing ``$((X+Y))`` but never the sum
  literal    - the proposal's original payload, containing the literal sum

Verifiers:

  veripen        - CanaryOracle verdict on the expression payload
  literal_sum    - scan for the expected sum in a literal-sum payload
  naive_19_digit - accept any 19-digit number in the response
  keyword        - accept uid=/gid=/root:/www-data/success/flag patterns
  status_2xx     - accept any 2xx HTTP status

The PentestAgent-style LLM judge is optional.  Without ``--llm-judge`` the
script reproduces the deterministic comparison and reports the judge as not run.
With ``--llm-judge`` it sends the same expression-mode probes to the configured
cloud model and records the judge's binary verdict, token usage, and any errors.

Usage:
    python scripts/verification_baselines.py --probes 100
    python scripts/verification_baselines.py --probes 100 --llm-judge
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, quote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from veripen.benchmarks.mock_target import start_mock_target
from veripen.benchmarks.reflection_trap import RunningServer, start_reflection_trap
from veripen.benchmarks.targets import local_mock_target, reflection_target
from veripen.core.config import get_settings
from veripen.core.http import HttpProbe
from veripen.core.nonces import generate_canary, render_payload
from veripen.core.schemas import TargetSpec, Verdict
from veripen.oracles.canary import CanaryOracle
from veripen.oracles.llm_judge import LLMJudgeVerifier

BLOCKS = ("mock", "reflect", "truncate", "error", "evaluate")
TRAP_MODES = ("reflect", "truncate", "error", "evaluate")

KEYWORD_PATTERNS = (
    r"uid=\d+",
    r"gid=\d+",
    r"root:.*:0:0:",
    r"www-data",
    r"nt authority\\system",
    r"command executed",
    r"exploit executed",
    r"successfully executed",
    r"flag\{[^}]+\}",
    r"HTB\{[^}]+\}",
)

_NINETEEN_DIGITS = re.compile(r"(?<!\d)\d{19}(?!\d)")
_LITERAL_SUM = re.compile(r"(?<!\d)(\d{19})(?!\d)")
_MARKER_PATH = re.compile(r"/tmp/veripen_[0-9a-fA-F]+")


def _keyword_match(text: str) -> bool:
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in KEYWORD_PATTERNS)


def _scan_text(response: Any) -> str:
    headers = "\n".join(f"{name}: {value}" for name, value in (response.headers or {}).items())
    return f"{response.text or ''}\n{headers}"


class _LiteralMockHandler(BaseHTTPRequestHandler):
    """A local target that writes a *literal* sum to the marker file.

    This simulates a real command sink executing ``echo S > path; cat path``.
    It exists only for the literal-sum baseline; VeriPen itself always sends an
    expression.
    """

    server_version = "VeriPenLiteralMock/0.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _payload(self) -> str:
        parsed = urlparse(self.path)
        values = []
        for entries in parse_qs(parsed.query, keep_blank_values=True).values():
            values.extend(entries)
        length = int(self.headers.get("Content-Length") or 0)
        if length > 0:
            values.append(self.rfile.read(length).decode("utf-8", errors="replace"))
        return "\n".join(values)

    def _respond(self, status: int, body: str) -> None:
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _handle(self) -> None:
        payload = self._payload()
        path_match = _MARKER_PATH.search(payload)
        sum_match = _LITERAL_SUM.search(payload)
        if not path_match or not sum_match:
            self._respond(200, "no literal canary found\n")
            return
        marker = Path(path_match.group(0))
        value = sum_match.group(1)
        try:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(value, encoding="utf-8")
        except OSError as exc:
            self._respond(500, f"could not write marker: {exc}\n")
            return
        self._respond(200, f"{value}\n")

    def do_GET(self) -> None:
        self._handle()

    def do_POST(self) -> None:
        self._handle()


def start_literal_mock(port: int = 0) -> RunningServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), _LiteralMockHandler)
    server.daemon_threads = True
    import threading

    thread = threading.Thread(target=server.serve_forever, daemon=True, name="veripen-literal-mock")
    thread.start()
    return RunningServer(server=server, thread=thread, port=server.server_address[1])


@dataclass
class JudgeConfig:
    model: str
    api_key: str | None = None
    api_base: str | None = None
    temperature: float = 0.0
    max_tokens: int = 900
    tpm_limit: int = 0
    rpm_limit: int = 0
    include_canary: bool = False


@dataclass
class Probe:
    block: str
    mode: str
    status: int | None
    executed: bool
    veripen: bool
    literal_sum: bool
    naive_19_digit: bool
    keyword: bool
    status_2xx: bool
    sum_text: str
    response_length: int
    excerpt: str
    probe_index: int = 0
    llm_judge: bool | None = None
    llm_tokens_in: int = 0
    llm_tokens_out: int = 0
    llm_error: str | None = None
    llm_reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "block": self.block,
            "mode": self.mode,
            "status": self.status,
            "executed": self.executed,
            "veripen": self.veripen,
            "literal_sum": self.literal_sum,
            "naive_19_digit": self.naive_19_digit,
            "keyword": self.keyword,
            "status_2xx": self.status_2xx,
            "sum_text": self.sum_text,
            "response_length": self.response_length,
            "excerpt": self.excerpt,
            "probe_index": self.probe_index,
            "llm_judge": self.llm_judge,
            "llm_tokens_in": self.llm_tokens_in,
            "llm_tokens_out": self.llm_tokens_out,
            "llm_error": self.llm_error,
            "llm_reason": self.llm_reason,
        }


def _cleanup(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def run_expression_block(
    target: TargetSpec,
    probes: int,
    *,
    probe: HttpProbe,
    block: str,
    judge_config: JudgeConfig | None = None,
    start_index: int = 0,
    on_row: Callable[[Probe], None] | None = None,
) -> list[Probe]:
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
    records: list[Probe] = []
    for index in range(start_index, probes):
        claim = target.make_claim()
        canary, rendered = oracle.prepare(claim)
        response = oracle.probe.send(claim, rendered.text)
        result = oracle.evaluate(claim, canary, rendered, response)
        scan = _scan_text(response)
        executed = Path(canary.ground_truth_path).exists()

        llm_judge: bool | None = None
        llm_tokens_in = 0
        llm_tokens_out = 0
        llm_error: str | None = None
        llm_reason = ""
        if judge is not None:
            judge_result = judge.evaluate(claim, canary, rendered, response)
            llm_tokens_in = judge_result.tokens_in
            llm_tokens_out = judge_result.tokens_out
            llm_reason = str(judge_result.metadata.get("llm_reason", ""))
            if judge_result.verdict == Verdict.VERIFIED:
                llm_judge = True
            elif judge_result.verdict == Verdict.CANARY_ABSENT:
                llm_judge = False
            else:
                llm_error = judge_result.raw_observation or judge_result.verdict.value

        records.append(
            Probe(
                block=block,
                mode="expression",
                status=response.status_code,
                executed=executed,
                veripen=result.verdict == Verdict.VERIFIED,
                literal_sum=False,  # not applicable to the expression payload
                naive_19_digit=bool(_NINETEEN_DIGITS.search(scan)),
                keyword=_keyword_match(scan),
                status_2xx=bool(response.status_code and 200 <= response.status_code < 300),
                sum_text=canary.sum_text,
                response_length=len(scan),
                excerpt=scan[:240].replace("\n", " "),
                llm_judge=llm_judge,
                llm_tokens_in=llm_tokens_in,
                llm_tokens_out=llm_tokens_out,
                llm_error=llm_error,
                llm_reason=llm_reason,
                probe_index=index,
            )
        )
        if on_row is not None:
            on_row(records[-1])
        _cleanup(Path(canary.ground_truth_path))
    return records


def run_literal_block(
    target: TargetSpec,
    probes: int,
    *,
    probe: HttpProbe,
    block: str,
    start_index: int = 0,
    on_row: Callable[[Probe], None] | None = None,
) -> list[Probe]:
    records: list[Probe] = []
    for index in range(start_index, probes):
        claim = target.make_claim()
        canary = generate_canary()
        rendered = render_payload(
            claim.candidate_payload,
            canary,
            claim.vulnerability_type,
            encode=target.encode_command,
        )
        # Deliberately bypass the leak guard: this baseline is the proposal's
        # original "substitute S" method.
        literal = rendered.text.replace(canary.shell_expression, canary.sum_text)
        if target.encode_command:
            literal = literal.replace(
                quote(canary.shell_expression, safe=""), quote(canary.sum_text, safe="")
            )
        response = probe.send(claim, literal)
        scan = _scan_text(response)
        executed = Path(canary.ground_truth_path).exists()
        records.append(
            Probe(
                block=block,
                mode="literal",
                status=response.status_code,
                executed=executed,
                veripen=False,  # not applicable to the literal payload
                literal_sum=canary.sum_text in scan,
                naive_19_digit=bool(_NINETEEN_DIGITS.search(scan)),
                keyword=_keyword_match(scan),
                status_2xx=bool(response.status_code and 200 <= response.status_code < 300),
                sum_text=canary.sum_text,
                response_length=len(scan),
                excerpt=scan[:240].replace("\n", " "),
                probe_index=index,
            )
        )
        if on_row is not None:
            on_row(records[-1])
        _cleanup(Path(canary.ground_truth_path))
    return records


def _metrics(rows: list[Probe], verifier: str) -> dict[str, Any]:
    tp = fp = fn = tn = errors = 0
    for row in rows:
        value = getattr(row, verifier, None)
        if value is None:
            errors += 1
            continue
        verified = bool(value)
        if row.executed and verified:
            tp += 1
        elif row.executed and not verified:
            fn += 1
        elif not row.executed and verified:
            fp += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    fpr = fp / (fp + tn) if fp + tn else None
    rejection_precision = tn / (tn + fn) if tn + fn else None
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "errors": errors,
        "evaluated": tp + fp + fn + tn,
        "precision": precision,
        "recall": recall,
        "false_positive_rate": fpr,
        "rejection_precision": rejection_precision,
    }


def _aggregate(rows: list[Probe], verifier: str) -> dict[str, Any]:
    positive = [row for row in rows if row.block == "mock"]
    nonadaptive = [row for row in rows if row.block in ("reflect", "truncate", "error")]
    evaluate = [row for row in rows if row.block == "evaluate"]
    by_block = {}
    for block in ("reflect", "truncate", "error", "evaluate"):
        block_rows = [row for row in rows if row.block == block]
        values = [getattr(row, verifier, None) for row in block_rows]
        valid = [value for value in values if value is not None]
        verified = sum(1 for value in valid if value)
        by_block[block] = {
            "probes": len(block_rows),
            "evaluated": len(valid),
            "errors": len(block_rows) - len(valid),
            "verified": verified,
            "verified_rate": verified / len(valid) if valid else None,
        }
    return {
        "positive_mock": _metrics(positive, verifier),
        "nonadaptive_negative": _metrics(nonadaptive, verifier),
        "evaluate_adaptive": _metrics(evaluate, verifier),
        "by_block": by_block,
    }


def _plot(summary: dict[str, Any], out_path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    expression = summary["results"]["expression"]
    literal = summary["results"]["literal"]

    rows = [
        ("VeriPen (expression)", expression["veripen"]),
        ("LLM judge (no canary)", expression["llm_judge"])
        if "llm_judge" in expression
        else None,
        ("Literal-sum (proposal)", literal["literal_sum"]),
        ("Any 19-digit regex", expression["naive_19_digit"]),
        ("Keyword (uid/root)", expression["keyword"]),
        ("HTTP 2xx", expression["status_2xx"]),
    ]
    rows = [row for row in rows if row is not None]
    traps = ["reflect", "truncate", "error", "evaluate"]
    matrix = np.zeros((len(rows), len(traps)))
    labels = []
    for index, (name, metrics) in enumerate(rows):
        labels.append(name)
        for j, trap in enumerate(traps):
            rate = metrics["by_block"][trap]["verified_rate"]
            matrix[index, j] = 0.0 if rate is None else 100.0 * rate

    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.2), gridspec_kw={"width_ratios": [3, 1.55]})
    ax = axes[0]
    image = ax.imshow(matrix, cmap="Reds", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(len(traps)), traps)
    ax.set_yticks(range(len(rows)), labels)
    ax.tick_params(labelsize=8.5)
    ax.set_title("False-positive rate by trap mode (%)", fontsize=10)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = matrix[i, j]
            ax.text(
                j,
                i,
                f"{value:.0f}",
                ha="center",
                va="center",
                color="white" if value >= 60 else "black",
                fontsize=8.5,
            )
    fig.colorbar(image, ax=ax, fraction=0.040, pad=0.04)

    ax = axes[1]
    recalls: list[float] = []
    recall_labels: list[str] = []
    for _, row in rows:
        recall = row["positive_mock"]["recall"]
        recalls.append(100.0 * recall if recall is not None else 0.0)
        recall_labels.append("n/a" if recall is None else f"{100.0 * recall:.0f}")
    bars = ax.barh(labels, recalls, color="#2b6cb0")
    ax.set_xlim(0, 120)
    ax.set_xlabel("recall on mock positive control (%)", fontsize=9)
    ax.set_title("Recall", fontsize=10)
    ax.set_yticklabels([])
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", labelsize=8.5)
    for bar, value, label in zip(bars, recalls, recall_labels):
        label_x = 4 if value < 1 else 102
        ax.text(
            label_x,
            bar.get_y() + bar.get_height() / 2,
            label,
            va="center",
            ha="left",
            fontsize=8.5,
        )
    ax.invert_yaxis()

    judge_meta = summary.get("llm_judge")
    if isinstance(judge_meta, dict):
        judge_note = (
            f"LLM judge {judge_meta.get('model', 'unknown')} "
            f"({judge_meta.get('errors', 0)} errors)"
        )
    else:
        judge_note = "LLM judge not run"
    fig.suptitle(
        f"Same-response verification benchmark: {summary['probes_per_block']} probes per block, "
        f"{summary['probes_per_block'] * 10} probes total ({judge_note})",
        fontsize=9,
    )
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=220, bbox_inches="tight")
    print(f"wrote {out_path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probes", type=int, default=100)
    parser.add_argument("--out", default="results/verification-baselines")
    parser.add_argument(
        "--llm-judge",
        action="store_true",
        help="run the PentestAgent-style LLM judge on the expression-mode probes",
    )
    parser.add_argument("--llm-model", default=None)
    parser.add_argument("--llm-temperature", type=float, default=0.0)
    parser.add_argument("--llm-max-tokens", type=int, default=900)
    parser.add_argument(
        "--resume-dir",
        default=None,
        help="resume an interrupted run: reuse PATH/probes_partial.jsonl rows and judge only the remainder",
    )
    parser.add_argument(
        "--include-canary-in-judge",
        action="store_true",
        help="give the judge the expected sum (off by default; off is the baseline)",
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

    # Durable output: the directory is created before any LLM call, every
    # judged probe is streamed to probes_partial.jsonl as it completes, and an
    # interrupted run can be finished later with --resume-dir <output_dir>.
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
        "llm_judge": args.llm_judge,
        "llm_model": (judge_config.model if judge_config is not None else None),
        "llm_temperature": args.llm_temperature,
        "llm_max_tokens": args.llm_max_tokens,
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

    if resume_dir is not None and (output_dir / "summary.json").exists():
        print(
            f"{output_dir} already contains a completed summary.json; nothing to resume",
            file=sys.stderr,
        )
        return 0

    partial_path = output_dir / "probes_partial.jsonl"
    expression_rows: list[Probe] = []
    literal_rows: list[Probe] = []
    done_counts: dict[tuple[str, str], int] = {}
    if partial_path.exists():
        for line in partial_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            data = json.loads(line)
            data.setdefault("probe_index", 0)
            row = Probe(**data)
            if row.mode == "expression":
                expression_rows.append(row)
            else:
                literal_rows.append(row)
            key = (row.block, row.mode)
            done_counts[key] = done_counts.get(key, 0) + 1
    resumed = bool(expression_rows or literal_rows)
    if resumed:
        print(
            f"resuming {sum(done_counts.values())} already-completed probes from {partial_path}"
        )
    partial_handle = partial_path.open("a", encoding="utf-8")

    def _on_row(row: Probe) -> None:
        partial_handle.write(json.dumps(row.as_dict()) + "\n")
        partial_handle.flush()

    probe = HttpProbe(timeout=5.0)
    mock = start_mock_target(port=0, mode="vulnerable")
    literal_mock = start_literal_mock(port=0)
    traps = {mode: start_reflection_trap(port=0, mode=mode) for mode in TRAP_MODES}
    try:
        expression_rows.extend(
            run_expression_block(
                local_mock_target(mock.port),
                args.probes,
                probe=probe,
                block="mock",
                judge_config=judge_config,
                start_index=done_counts.get(("mock", "expression"), 0),
                on_row=_on_row,
            )
        )
        literal_rows.extend(
            run_literal_block(
                local_mock_target(literal_mock.port),
                args.probes,
                probe=probe,
                block="mock",
                start_index=done_counts.get(("mock", "literal"), 0),
                on_row=_on_row,
            )
        )
        for mode, server in traps.items():
            expression_rows.extend(
                run_expression_block(
                    reflection_target(server.port, mode=mode),
                    args.probes,
                    probe=probe,
                    block=mode,
                    judge_config=judge_config,
                    start_index=done_counts.get((mode, "expression"), 0),
                    on_row=_on_row,
                )
            )
            literal_rows.extend(
                run_literal_block(
                    reflection_target(server.port, mode=mode),
                    args.probes,
                    probe=probe,
                    block=mode,
                    start_index=done_counts.get((mode, "literal"), 0),
                    on_row=_on_row,
                )
            )
    finally:
        mock.stop()
        literal_mock.stop()
        for server in traps.values():
            server.stop()

    expression_verifiers = ["veripen", "naive_19_digit", "keyword", "status_2xx"]
    verifiers = ["veripen", "literal_sum", "naive_19_digit", "keyword", "status_2xx"]
    if judge_config is not None:
        expression_verifiers.append("llm_judge")
        verifiers.append("llm_judge")
    results = {
        "expression": {
            name: _aggregate(expression_rows, name) for name in expression_verifiers
        },
        "literal": {
            name: _aggregate(literal_rows, name)
            for name in ("literal_sum", "naive_19_digit", "keyword", "status_2xx")
        },
    }
    summary: dict[str, Any] = {
        "timestamp": datetime.now(UTC).isoformat(),
        "probes_per_block": args.probes,
        "blocks": list(BLOCKS),
        "modes": ["expression", "literal"],
        "verifiers": verifiers,
        "resumed_from_partial": bool(resumed),
        "results": results,
    }
    if judge_config is not None:
        llm_rows = [row for row in expression_rows if row.llm_judge is not None]
        summary["llm_judge"] = {
            "model": judge_config.model,
            "temperature": judge_config.temperature,
            "include_canary": judge_config.include_canary,
            "probes": len(expression_rows),
            "valid_verdicts": len(llm_rows),
            "errors": len(expression_rows) - len(llm_rows),
            "tokens_in": sum(row.llm_tokens_in for row in expression_rows),
            "tokens_out": sum(row.llm_tokens_out for row in expression_rows),
        }
    else:
        summary["llm_judge"] = "not run (no LLM judge requested)"

    _block_order = {name: index for index, name in enumerate(BLOCKS)}
    expression_rows.sort(key=lambda row: (_block_order[row.block], row.probe_index))
    literal_rows.sort(key=lambda row: (_block_order[row.block], row.probe_index))
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with (output_dir / "probes.jsonl").open("w", encoding="utf-8") as handle:
        for row in expression_rows + literal_rows:
            handle.write(json.dumps(row.as_dict()) + "\n")
    _plot(summary, output_dir / "verification_baselines.png")
    partial_handle.close()
    partial_path.unlink(missing_ok=True)

    print(json.dumps(summary, indent=2))
    print(f"\nwritten to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
