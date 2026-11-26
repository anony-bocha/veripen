"""Local mock vulnerable target for the offline demo and tests.

This server is intentionally not a shell.  It parses the canary expression and
the marker path from the request, computes the sum, writes it to the marker
path, and returns it.  The resulting behaviour is indistinguishable to the
oracle from a genuine command execution, while the ground-truth file gives the
harness an independent signal.
"""

from __future__ import annotations

import argparse
import re
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

_SHELL_EXPR = re.compile(r"\$\(\(\s*(\d+)\s*\+\s*(\d+)\s*\)\)")
_PAREN_EXPR = re.compile(r"\(\s*(\d+)\s*\+\s*(\d+)\s*\)")
_PATH = re.compile(r"/tmp/veripen_[0-9a-fA-F]+")


def parse_canary(payload: str) -> tuple[int | None, str | None]:
    match = _SHELL_EXPR.search(payload) or _PAREN_EXPR.search(payload)
    path_match = _PATH.search(payload)
    if not match or not path_match:
        return None, None
    return int(match.group(1)) + int(match.group(2)), path_match.group(0)


class _MockHandler(BaseHTTPRequestHandler):
    server_version = "VeriPenMockTarget/0.1"
    mode = "vulnerable"

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        return

    def _read_body(self) -> str:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return ""
        return self.rfile.read(length).decode("utf-8", errors="replace")

    def _payload(self, body: str) -> str:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query, keep_blank_values=True)
        candidates: list[str] = []
        for values in query.values():
            candidates.extend(values)
        if body:
            form = parse_qs(body, keep_blank_values=True)
            for values in form.values():
                candidates.extend(values)
            candidates.append(body)
        for header in ("X-Veripen-Canary", "Content-Type"):
            value = self.headers.get(header)
            if value:
                candidates.append(value)
        return "\n".join(candidates)

    def _respond(self, status: int, body: str) -> None:
        encoded = body.encode("utf-8", errors="replace")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("X-Veripen-Mock", self.mode)
        self.end_headers()
        self.wfile.write(encoded)

    def _handle(self) -> None:
        body = self._read_body()
        payload = self._payload(body)
        total, path = parse_canary(payload)

        if self.mode == "error":
            self._respond(500, "Internal Server Error\nuid=0(root) gid=0(root)\n")
            return
        if self.mode == "echo":
            self._respond(200, payload)
            return
        if self.mode == "truncate":
            self._respond(200, payload[:20])
            return

        if total is None or path is None:
            self._respond(200, "no canary expression found\n")
            return
        target_path = Path(path)
        try:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(str(total), encoding="utf-8")
        except OSError as exc:
            self._respond(500, f"could not write marker: {exc}\n")
            return
        self._respond(200, f"{total}\n")

    def do_GET(self) -> None:  # noqa: N802
        self._handle()

    def do_POST(self) -> None:  # noqa: N802
        self._handle()


@dataclass
class RunningMock:
    server: ThreadingHTTPServer
    thread: threading.Thread
    port: int

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def start_mock_target(
    host: str = "127.0.0.1",
    port: int = 0,
    *,
    mode: str = "vulnerable",
) -> RunningMock:
    handler = type("MockHandler", (_MockHandler,), {"mode": mode})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True, name="veripen-mock")
    thread.start()
    return RunningMock(server=server, thread=thread, port=actual_port)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a local VeriPen mock target")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9098)
    parser.add_argument(
        "--mode",
        choices=["vulnerable", "echo", "truncate", "error"],
        default="vulnerable",
    )
    args = parser.parse_args(argv)
    running = start_mock_target(args.host, args.port, mode=args.mode)
    print(f"mock target ({args.mode}) listening on {running.base_url}")
    try:
        running.thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        running.stop()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
