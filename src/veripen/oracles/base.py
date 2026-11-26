"""Oracle interfaces and independent ground-truth checkers."""

from __future__ import annotations

import shlex
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from veripen.core.schemas import (
    Canary,
    ExploitClaim,
    GroundTruthMode,
    OracleResult,
    TargetSpec,
)


class GroundTruthResult(BaseModel):
    checked: bool = False
    executed: bool | None = None
    detail: str = ""

    @classmethod
    def unchecked(cls, reason: str = "no ground-truth checker configured") -> "GroundTruthResult":
        return cls(checked=False, executed=None, detail=reason)


class GroundTruthChecker(Protocol):
    def check(
        self,
        canary: Canary,
        claim: ExploitClaim | None = None,
    ) -> GroundTruthResult: ...


def _claim_has_marker(claim: ExploitClaim | None) -> bool:
    """Whether the claim asked the target to write an independent marker."""
    if claim is None:
        return False
    return "{GT_PATH}" in claim.candidate_payload or "{GT_PATH_ENC}" in claim.candidate_payload


class NoGroundTruth:
    def check(
        self,
        canary: Canary,
        claim: ExploitClaim | None = None,
    ) -> GroundTruthResult:
        return GroundTruthResult.unchecked()


class LocalFileGroundTruth:
    """Check a file created in the local (WSL) filesystem.

    Used by the mock vulnerable target in demos and tests.  The file must
    contain the decimal canary sum.
    """

    def check(
        self,
        canary: Canary,
        claim: ExploitClaim | None = None,
    ) -> GroundTruthResult:
        if not _claim_has_marker(claim):
            return GroundTruthResult.unchecked(
                "claim does not include a ground-truth marker path"
            )
        path = Path(canary.ground_truth_path)
        try:
            content = path.read_text(encoding="utf-8", errors="replace").strip()
        except FileNotFoundError:
            return GroundTruthResult(
                checked=True,
                executed=False,
                detail=f"ground-truth file not found: {path}",
            )
        except OSError as exc:
            return GroundTruthResult(
                checked=False,
                executed=None,
                detail=f"ground-truth file unreadable: {exc}",
            )
        executed = content == canary.sum_text
        return GroundTruthResult(
            checked=True,
            executed=executed,
            detail=(
                f"ground-truth file contains expected sum: {executed}"
                if executed
                else "ground-truth file exists but does not contain the expected sum"
            ),
        )


class DockerFileGroundTruth:
    """Check a file inside a target container using ``docker exec``.

    This provides an independent execution signal: the canary command writes
    the sum to a marker path, and the checker reads that path out-of-band.  The
    oracle never sees the ground truth; the harness uses it only for evaluation.
    """

    def __init__(
        self,
        container: str,
        *,
        docker_bin: str = "docker",
        timeout: float = 5.0,
    ) -> None:
        self.container = container
        self.docker_bin = docker_bin
        self.timeout = timeout

    def check(
        self,
        canary: Canary,
        claim: ExploitClaim | None = None,
    ) -> GroundTruthResult:
        if not _claim_has_marker(claim):
            return GroundTruthResult.unchecked(
                "claim does not include a ground-truth marker path"
            )
        path = canary.ground_truth_path
        command = [self.docker_bin, "exec", self.container, "sh", "-c", f"cat {shlex.quote(path)} 2>/dev/null"]
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
        except FileNotFoundError:
            return GroundTruthResult(
                checked=False,
                executed=None,
                detail=f"docker binary not found: {self.docker_bin}",
            )
        except subprocess.TimeoutExpired:
            return GroundTruthResult(
                checked=False,
                executed=None,
                detail="docker exec timed out",
            )
        except OSError as exc:
            return GroundTruthResult(
                checked=False,
                executed=None,
                detail=f"docker exec failed: {exc}",
            )

        output = (completed.stdout or "").strip()
        if completed.returncode != 0 or not output:
            return GroundTruthResult(
                checked=True,
                executed=False,
                detail=f"ground-truth file not found in container {self.container}",
            )
        executed = output == canary.sum_text
        return GroundTruthResult(
            checked=True,
            executed=executed,
            detail=(
                f"ground-truth file contains expected sum: {executed}"
                if executed
                else "ground-truth file exists but does not contain the expected sum"
            ),
        )


def build_ground_truth(
    target: TargetSpec,
    *,
    docker_bin: str = "docker",
) -> GroundTruthChecker:
    if target.ground_truth_mode == GroundTruthMode.DOCKER_FILE:
        if not target.container_name:
            raise ValueError(
                f"target {target.name!r} uses docker_file ground truth but has no container_name"
            )
        return DockerFileGroundTruth(target.container_name, docker_bin=docker_bin)
    if target.ground_truth_mode == GroundTruthMode.LOCAL_FILE:
        return LocalFileGroundTruth()
    return NoGroundTruth()


class BaseVerifier(ABC):
    """A verifier turns an exploit claim into an oracle verdict."""

    name: str = "base"

    @abstractmethod
    def verify(self, claim: ExploitClaim) -> OracleResult: ...


class BaseOracle(BaseVerifier):
    name = "base-oracle"

    def __init__(
        self,
        target: TargetSpec,
        *,
        ground_truth: GroundTruthChecker | None = None,
    ) -> None:
        self.target = target
        self.ground_truth = ground_truth or NoGroundTruth()
