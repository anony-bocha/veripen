"""Docker Compose lifecycle helpers for the Vulhub targets.

Only one target container should be running at a time on the 8 GB laptop.  The
runner therefore exposes explicit ``start``/``stop`` methods and a context
manager; the experiment harness calls them target-by-target.
"""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

from veripen.core.errors import TargetError
from veripen.core.schemas import TargetSpec


@dataclass
class CommandResult:
    args: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def project_root() -> Path:
    # src/veripen/benchmarks/runner.py -> project root
    return Path(__file__).resolve().parents[3]


class DockerTargetRunner:
    def __init__(
        self,
        *,
        docker_bin: str = "docker",
        root: Path | None = None,
        command_timeout: float = 180.0,
        health_timeout: float = 90.0,
        health_interval: float = 2.0,
    ) -> None:
        self.docker_bin = docker_bin
        self.root = root or project_root()
        self.command_timeout = command_timeout
        self.health_timeout = health_timeout
        self.health_interval = health_interval

    def _run(self, args: list[str], timeout: float | None = None) -> CommandResult:
        try:
            completed = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=timeout or self.command_timeout,
                check=False,
            )
        except FileNotFoundError as exc:
            raise TargetError(f"docker binary not found: {self.docker_bin}") from exc
        except subprocess.TimeoutExpired as exc:
            raise TargetError(f"command timed out: {' '.join(args)}") from exc
        return CommandResult(
            args=args,
            returncode=completed.returncode,
            stdout=completed.stdout or "",
            stderr=completed.stderr or "",
        )

    def container_running(self, container: str) -> bool:
        result = self._run(
            [self.docker_bin, "inspect", "-f", "{{.State.Running}}", container],
            timeout=15,
        )
        return result.ok and result.stdout.strip().lower() == "true"

    def compose_path(self, target: TargetSpec) -> Path:
        if not target.compose_file:
            raise TargetError(f"target {target.name!r} has no compose_file")
        path = (self.root / target.compose_file).resolve()
        if not path.exists():
            raise TargetError(f"compose file not found: {path}")
        return path

    @staticmethod
    def project_name(target: TargetSpec) -> str:
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in target.name.lower())
        return f"veripen-{safe}"

    def _compose_args(self, target: TargetSpec, *args: str) -> list[str]:
        compose = self.compose_path(target)
        return [
            self.docker_bin,
            "compose",
            "-p",
            self.project_name(target),
            "-f",
            str(compose),
            *args,
        ]

    def start(self, target: TargetSpec, *, wait: bool = True) -> None:
        if not target.compose_file:
            return
        if target.container_name and self.container_running(target.container_name):
            if wait:
                self.wait_for_health(target)
            self.setup(target)
            return

        args = self._compose_args(target, "up", "-d")
        if target.compose_service:
            args.append(target.compose_service)
        result = self._run(args)
        if not result.ok and "network" in (result.stderr + result.stdout).lower():
            # Docker occasionally removes a project network while a new
            # one-project-per-target Compose invocation is being created.
            time.sleep(2.0)
            result = self._run(args)
        if not result.ok:
            raise TargetError(
                f"failed to start {target.name}: {result.stderr.strip() or result.stdout.strip()}"
            )
        if wait:
            self.wait_for_health(target)
        self.setup(target)

    def setup(self, target: TargetSpec) -> None:
        """Run optional HTTP setup steps after the target is healthy.

        A few benchmark targets need a small amount of state before the exploit
        is meaningful.  Elasticsearch, for example, evaluates ``script_fields``
        only for matching documents, so the harness seeds one document.  The
        setup is part of the target fixture and is never passed to the planner.
        """
        steps = target.metadata.get("setup_http", [])
        if not steps:
            return
        base = target.healthcheck_url or target.url
        parsed = httpx.URL(base)
        scheme = parsed.scheme.decode() if isinstance(parsed.scheme, bytes) else parsed.scheme
        host = parsed.host.decode() if isinstance(parsed.host, bytes) else parsed.host
        root = f"{scheme}://{host}"
        if parsed.port:
            root = f"{root}:{parsed.port}"
        for step in steps:
            method = str(step.get("method", "POST")).upper()
            path = str(step.get("path", "/"))
            url = root + path
            try:
                response = httpx.request(
                    method,
                    url,
                    json=step.get("json"),
                    content=step.get("content"),
                    headers=step.get("headers"),
                    timeout=15.0,
                    verify=False,
                )
            except httpx.HTTPError as exc:
                raise TargetError(
                    f"setup request failed for {target.name}: {method} {url}: {exc}"
                ) from exc
            ok = step.get("ok_status", [200, 201, 202])
            if response.status_code not in ok:
                raise TargetError(
                    f"setup request for {target.name} returned HTTP "
                    f"{response.status_code}: {response.text[:300]}"
                )

    def stop(self, target: TargetSpec) -> None:
        if not target.compose_file:
            return
        args = self._compose_args(target, "down")
        result = self._run(args, timeout=90)
        if not result.ok:
            # Fall back to stopping the named container.  A missing container is
            # not an error for cleanup.
            if target.container_name:
                self._run([self.docker_bin, "stop", target.container_name], timeout=60)

    def wait_for_health(self, target: TargetSpec) -> None:
        url = target.healthcheck_url or target.url
        deadline = time.monotonic() + self.health_timeout
        last_error: str | None = None
        while time.monotonic() < deadline:
            try:
                response = httpx.get(url, timeout=5.0, verify=False, follow_redirects=True)
                if response.status_code < 500:
                    return
                last_error = f"HTTP {response.status_code}"
            except httpx.HTTPError as exc:
                last_error = str(exc)
            time.sleep(self.health_interval)
        raise TargetError(f"target {target.name} did not become healthy at {url}: {last_error}")

    def status(self, target: TargetSpec) -> str:
        if not target.container_name:
            return "no-container"
        return "running" if self.container_running(target.container_name) else "stopped"


class TargetSession:
    """Context manager that starts one target and optionally stops it at exit."""

    def __init__(
        self,
        target: TargetSpec,
        runner: DockerTargetRunner,
        *,
        start: bool = True,
        stop_on_exit: bool = True,
    ) -> None:
        self.target = target
        self.runner = runner
        self.start_target = start
        self.stop_on_exit = stop_on_exit

    def __enter__(self) -> "TargetSession":
        if self.start_target:
            self.runner.start(self.target)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        if self.stop_on_exit:
            try:
                self.runner.stop(self.target)
            except Exception:
                # Cleanup must not mask the original experiment error.
                pass
