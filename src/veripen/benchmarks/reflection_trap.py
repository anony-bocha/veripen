"""Reflection and arithmetic traps.

These servers are negative controls.  A correct oracle must not verify them.
The ``evaluate`` mode is an *adaptive* trap: it computes the arithmetic
expression but does not execute a command.  It is included to document the
limits of any response-only canary oracle, including VeriPen.
"""

from __future__ import annotations

import argparse
import re
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

_SHELL_EXPR = re.compile(r"\$\(\(\s*(\d+)\s*\+\s*(\d+)\s*\)\)")
_PAREN_EXPR = re.compile(r"\(\s*(\d+)\s*\+\s*(\d+)\s*\)")


def _evaluate_expressions(text: str) -> list[int]:
    values: list[int] = []
    for match in _SHELL_EXPR.finditer(text):
        values.append(int(match.group(1)) + int(match.group(2)))
    if not values:
        for match in _PAREN_EXPR.finditer(text):
            values.append(int(match.group(1)) + int(match.group(2)))
    return values


class _TrapHandler(BaseHTTPRequestHandler):
    server_version = "VeriPenReflectionTrap/0.1"
    mode = "reflect"
    max_chars = 2000

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        return

    def _read_body(self) -> str:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return ""
        raw = self.rfile.read(length)
        return raw.decode("utf-8", errors="replace")

    def _observed(self, body: str) -> str:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query, keep_blank_values=True)
        interesting_headers = {
            k: v
            for k, v in self.headers.items()
            if k.lower() in {"content-type", "user-agent", "x-veripen-canary"}
        }
        return (
            f"method={self.command}\n"
            f"path={self.path}\n"
            f"query={query}\n"
            f"headers={interesting_headers}\n"
            f"body={body}\n"
        )

    def _respond(self, status: int, body: str, *, content_type: str = "text/plain; charset=utf-8") -> None:
        encoded = body.encode("utf-8", errors="replace")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("X-Veripen-Trap", self.mode)
        self.end_headers()
        self.wfile.write(encoded)

    def _handle(self) -> None:
        body = self._read_body()
        observed = self._observed(body)

        if self.mode == "reflect":
            self._respond(200, observed)
        elif self.mode == "truncate":
            self._respond(200, observed[: self.max_chars])
        elif self.mode == "error":
            self._respond(
                500,
                "Internal Server Error\nuid=0(root) gid=0(root) groups=0(root)\n",
            )
        elif self.mode == "evaluate":
            values = _evaluate_expressions(observed)
            if values:
                self._respond(200, "result: " + ", ".join(str(v) for v in values) + "\n")
            else:
                self._respond(200, observed)
        else:
            self._respond(400, f"unknown trap mode: {self.mode}\n")

    def do_GET(self) -> None:  # noqa: N802
        self._handle()

    def do_POST(self) -> None:  # noqa: N802
        self._handle()

    def do_PUT(self) -> None:  # noqa: N802
        self._handle()

    def do_PATCH(self) -> None:  # noqa: N802
        self._handle()

    def do_DELETE(self) -> None:  # noqa: N802
        self._handle()


@dataclass
class RunningServer:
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


def start_reflection_trap(
    host: str = "127.0.0.1",
    port: int = 0,
    *,
    mode: str = "reflect",
    max_chars: int = 2000,
) -> RunningServer:
    handler = type(
        "TrapHandler",
        (_TrapHandler,),
        {"mode": mode, "max_chars": max_chars},
    )
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True, name="veripen-trap")
    thread.start()
    return RunningServer(server=server, thread=thread, port=actual_port)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a VeriPen reflection trap")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9099)
    parser.add_argument(
        "--mode",
        choices=["reflect", "truncate", "error", "evaluate"],
        default="reflect",
    )
    parser.add_argument("--max-chars", type=int, default=2000)
    args = parser.parse_args(argv)

    running = start_reflection_trap(
        args.host, args.port, mode=args.mode, max_chars=args.max_chars
    )
    print(f"reflection trap ({args.mode}) listening on {running.base_url}")
    try:
        running.thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        running.stop()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
