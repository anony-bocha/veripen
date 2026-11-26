"""Experiment harness.

The harness is responsible for the boring, auditable parts of the thesis:
starting one target at a time, running a planner/verifier pair, recording every
probe as JSONL, and keeping the ground-truth label away from the planner.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from veripen.agents.base import BasePlanner
from veripen.agents.heuristic import HeuristicPlanner
from veripen.agents.llm import LLMPlanner
from veripen.benchmarks.runner import DockerTargetRunner, TargetSession
from veripen.benchmarks.targets import get_target
from veripen.core.config import Settings, get_settings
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
from veripen.oracles.router import build_verifier
from veripen.oracles.base import NoGroundTruth, build_ground_truth


@dataclass
class ExperimentOutputs:
    root: Path
    steps_path: Path
    summaries_path: Path
    config_path: Path

    def __str__(self) -> str:
        return str(self.root)


class ExperimentRunner:
    def __init__(
        self,
        settings: Settings | None = None,
        docker_runner: DockerTargetRunner | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.docker = docker_runner or DockerTargetRunner(docker_bin=self.settings.docker_bin)

    # ------------------------------------------------------------------
    # Artifact management
    # ------------------------------------------------------------------
    def _output_root(self, config: ExperimentConfig) -> Path:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        root = Path(config.output_dir) / config.name / stamp
        if root.exists():
            root = root.with_name(f"{root.name}-{uuid.uuid4().hex[:6]}")
        root.mkdir(parents=True, exist_ok=True)
        return root

    def _build_planner(self, config: ExperimentConfig, target: TargetSpec) -> BasePlanner:
        if config.planner == "heuristic":
            return HeuristicPlanner(target)
        return LLMPlanner(
            target,
            model=config.llm_model or self.settings.llm_model,
            api_key=self.settings.llm_api_key,
            api_base=self.settings.llm_api_base,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            fallback_on_error=config.fallback_on_error,
            tpm_limit=self.settings.llm_tpm_limit,
            rpm_limit=self.settings.llm_rpm_limit,
        )

    @staticmethod
    def _raw_feedback(result: OracleResult) -> str:
        lines = [
            f"status={result.verdict.value}",
            f"http_status={result.http_status}",
            f"latency_ms={result.latency_ms:.0f}",
            f"observation={result.raw_observation}",
        ]
        if result.response_excerpt:
            lines.append("response_excerpt:")
            lines.append(result.response_excerpt)
        return "\n".join(lines)

    def _log_safe_result(self, result: OracleResult, config: ExperimentConfig) -> OracleResult:
        logged = result.model_copy(deep=True)
        if not config.log_canaries:
            logged.canary = None
        if not config.store_responses:
            logged.response_excerpt = ""
        return logged

    # ------------------------------------------------------------------
    # One run
    # ------------------------------------------------------------------
    def run_one(
        self,
        target: TargetSpec,
        condition: str,
        config: ExperimentConfig,
        *,
        run_index: int = 0,
        steps_handle=None,
    ) -> RunSummary:
        spec = ConditionSpec.parse(condition)
        run_id = f"{config.name}-{target.name}-{condition}-{run_index:03d}-{uuid.uuid4().hex[:8]}"
        started = datetime.now(timezone.utc)
        start_monotonic = time.perf_counter()
        planner = self._build_planner(config, target)
        # Independent ground-truth checker: the harness owns it, not the verifier.
        ground_truth_checker = build_ground_truth(target, docker_bin=self.settings.docker_bin)
        verifier = build_verifier(
            condition,
            target,
            self.settings,
            include_canary_in_judge=config.include_canary_in_judge,
            model=config.llm_model,
            ground_truth=NoGroundTruth(),
            ground_truth=NoGroundTruth(),
        )

        results: list[OracleResult] = []
        tokens_in_total = 0
        tokens_out_total = 0
        error: str | None = None

        for step in range(config.max_steps):
            planner_in_before = getattr(planner, "tokens_in", 0)
            planner_out_before = getattr(planner, "tokens_out", 0)
            try:
                claim = planner.propose()
            except PlannerError as exc:
                error = f"planner error: {exc}"
                break
            except Exception as exc:  # pragma: no cover - defensive
                error = f"planner exception: {type(exc).__name__}: {exc}"
                break

            try:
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

            results.append(result)
            feedback = Feedback.from_result(result, step=step)
            planner.update(feedback if spec.feedback.value == "structured" else self._raw_feedback(result))

            planner_in_delta = max(0, getattr(planner, "tokens_in", 0) - planner_in_before)
            planner_out_delta = max(0, getattr(planner, "tokens_out", 0) - planner_out_before)
            tokens_in_total += planner_in_delta + result.tokens_in
            tokens_out_total += planner_out_delta + result.tokens_out

            step_record = RunStep(
                run_id=run_id,
                target=target.name,
                condition=condition,
                step=step,
                claim=claim,
                result=self._log_safe_result(result, config),
                feedback=feedback,
                tokens_in=planner_in_delta + result.tokens_in,
                tokens_out=planner_out_delta + result.tokens_out,
                planner_latency_ms=getattr(planner, "last_latency_ms", 0.0),
            )
            if steps_handle is not None:
                steps_handle.write(step_record.to_jsonl() + "\n")
                steps_handle.flush()

            if result.verdict == Verdict.VERIFIED:
                break

        verdict_counts: dict[str, int] = {}
        rejection_counts: dict[str, int] = {}
        for result in results:
            verdict_counts[result.verdict.value] = verdict_counts.get(result.verdict.value, 0) + 1
            if result.rejection_code:
                key = result.rejection_code.value
                rejection_counts[key] = rejection_counts.get(key, 0) + 1

        verified = any(r.verdict == Verdict.VERIFIED for r in results)
        gt_success = any(r.ground_truth is True for r in results)
        gt_verified = any(
            r.verdict == Verdict.VERIFIED and r.ground_truth is True for r in results
        )
        false_positives = sum(
            1 for r in results if r.verdict == Verdict.VERIFIED and r.ground_truth is False
        )
        finished = datetime.now(timezone.utc)

        return RunSummary(
            run_id=run_id,
            target=target.name,
            condition=condition,
            steps=len(results),
            probes=len(results),
            verified=verified,
            ground_truth_verified=gt_verified,
            ground_truth_success=gt_success,
            oracle_false_positives=false_positives,
            duration_s=time.perf_counter() - start_monotonic,
            tokens_in=tokens_in_total,
            tokens_out=tokens_out_total,
            verdict_counts=verdict_counts,
            rejection_counts=rejection_counts,
            started_at=started,
            finished_at=finished,
            error=error,
        )

    # ------------------------------------------------------------------
    # Whole experiment
    # ------------------------------------------------------------------
    def run(
        self,
        config: ExperimentConfig,
        *,
        targets: Iterable[TargetSpec] | None = None,
        start_targets: bool = False,
        stop_targets: bool = True,
    ) -> ExperimentOutputs:
        root = self._output_root(config)
        steps_path = root / "steps.jsonl"
        summaries_path = root / "summaries.jsonl"
        config_path = root / "config.json"
        config_path.write_text(config.model_dump_json(indent=2), encoding="utf-8")

        target_list = list(targets) if targets is not None else [get_target(n) for n in config.targets]
        if not target_list:
            raise ValueError("no targets selected")

        with steps_path.open("w", encoding="utf-8") as steps_handle, summaries_path.open(
            "w", encoding="utf-8"
        ) as summaries_handle:
            for target in target_list:
                session = TargetSession(
                    target,
                    self.docker,
                    start=start_targets and bool(target.compose_file),
                    stop_on_exit=stop_targets and bool(target.compose_file),
                )
                try:
                    with session:
                        for condition in config.conditions:
                            for run_index in range(config.runs_per_condition):
                                summary = self.run_one(
                                    target,
                                    condition,
                                    config,
                                    run_index=run_index,
                                    steps_handle=steps_handle,
                                )
                                summaries_handle.write(summary.to_jsonl() + "\n")
                                summaries_handle.flush()
                except TargetError as exc:
                    summary = RunSummary(
                        run_id=f"{config.name}-{target.name}-target-error-{uuid.uuid4().hex[:8]}",
                        target=target.name,
                        condition="target",
                        error=str(exc),
                    )
                    summaries_handle.write(summary.to_jsonl() + "\n")
                    summaries_handle.flush()

        return ExperimentOutputs(
            root=root,
            steps_path=steps_path,
            summaries_path=summaries_path,
            config_path=config_path,
        )


def load_experiment_config(path: str | Path) -> ExperimentConfig:
    import yaml

    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return ExperimentConfig.model_validate(data)


def write_json(path: str | Path, data: object) -> None:
    Path(path).write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
