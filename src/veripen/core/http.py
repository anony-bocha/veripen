"""HTTP request construction and probing.

The probe is deliberately target-agnostic: the oracle renders the payload, and
this module places it into the injection point described by the claim.  A
target-specific request builder can be added without changing the oracle.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import time
from typing import Any
from urllib.parse import quote, urlencode

import httpx
from pydantic import BaseModel, Field

from veripen.core.schemas import ExploitClaim, InjectionPoint


class ProbeResponse(BaseModel):
    model_config = {"extra": "ignore"}

    status_code: int | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    text: str = ""
    content_length: int = 0
    elapsed_ms: float = 0.0
    error: str | None = None
    error_type: str | None = None
    request_url: str = ""
    request_method: str = ""
    response_hash: str = ""

    @property
    def ok(self) -> bool:
        return self.error is None and self.status_code is not None


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def set_nested(mapping: dict[str, Any], dotted_key: str, value: Any) -> None:
    """Set ``a.b.c`` in a nested dict, creating intermediate dicts."""
    parts = dotted_key.split(".")
    current = mapping
    for part in parts[:-1]:
        nxt = current.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            current[part] = nxt
        current = nxt
    current[parts[-1]] = value


class HttpProbe:
    def __init__(
        self,
        *,
        timeout: float = 10.0,
        follow_redirects: bool = True,
        verify_tls: bool = True,
        user_agent: str = "VeriPen/0.1 (+thesis research)",
        max_response_bytes: int = 4_000_000,
        header_backend: str = "auto",
    ) -> None:
        self.timeout = timeout
        self.follow_redirects = follow_redirects
        self.verify_tls = verify_tls
        self.user_agent = user_agent
        self.max_response_bytes = max_response_bytes
        if header_backend not in {"auto", "httpx", "curl"}:
            raise ValueError("header_backend must be auto, httpx, or curl")
        self.header_backend = header_backend

    def build_request(self, claim: ExploitClaim, payload: str) -> dict[str, Any]:
        """Return kwargs for ``httpx.Client.request`` plus a URL/method."""
        headers = {
            "User-Agent": self.user_agent,
            **{k: v for k, v in claim.headers.items() if k.lower() != "user-agent"},
        }
        method = claim.http_method.upper()
        url = claim.target_url
        content: str | None = None
        params: dict[str, str] | None = None
        json_body: dict[str, Any] | None = None

        if claim.injection_point in {InjectionPoint.POST_BODY, InjectionPoint.RAW_BODY}:
            if claim.parameter_name:
                content = urlencode({claim.parameter_name: payload})
                headers.setdefault("Content-Type", claim.content_type)
            else:
                content = payload
                headers.setdefault("Content-Type", claim.content_type)
        elif claim.injection_point == InjectionPoint.QUERY_PARAM:
            params = {claim.parameter_name or "cmd": payload}
        elif claim.injection_point == InjectionPoint.HTTP_HEADER:
            header_name = claim.parameter_name or "X-Veripen-Canary"
            headers[header_name] = payload
        elif claim.injection_point == InjectionPoint.JSON_FIELD:
            json_body = {}
            set_nested(json_body, claim.parameter_name or "cmd", payload)
            headers.setdefault("Content-Type", "application/json")
        elif claim.injection_point == InjectionPoint.URL_PATH:
            # URL-path exploits (S2-057) need control over their own escaping.
            # Preserve existing percent escapes and path separators while
            # encoding spaces, quotes, parentheses, and shell punctuation.
            suffix = payload if payload.startswith("/") else "/" + payload
            url = url.rstrip("/") + quote(suffix, safe="/%")
        else:  # pragma: no cover - defensive
            raise ValueError(f"unsupported injection point: {claim.injection_point}")

        return {
            "method": method,
            "url": url,
            "headers": headers,
            "content": content,
            "params": params,
            "json": json_body,
        }

    def _send_curl(self, claim: ExploitClaim, payload: str) -> ProbeResponse:
        """Header-injection path through ``curl``.

        Some framework targets commit a response and then close the connection
        while the error handler runs.  ``httpx`` discards the partial body and
        reports an incomplete-chunked-read error; ``curl`` still returns the
        bytes it received, which is enough for the canary scan.  This is also
        the fallback the proposal anticipated for header-based OGNL payloads.
        """
        request = self.build_request(claim, payload)
        url = str(request["url"])
        params = request.get("params")
        if params:
            separator = "&" if "?" in url else "?"
            url = f"{url}{separator}{urlencode(params)}"

        args = [
            "curl",
            "-sS",
            "-i",
            "-g",
            "--path-as-is",
            "--http1.1",
            "--max-time",
            f"{self.timeout:g}",
            "--connect-timeout",
            f"{min(5.0, self.timeout):g}",
            "-X",
            str(request["method"]),
        ]
        if self.follow_redirects:
            args.append("-L")
        if not self.verify_tls:
            args.append("-k")
        for name, value in request["headers"].items():
            args.extend(["-H", f"{name}: {value}"])
        if request.get("json") is not None:
            args.extend(["-d", json.dumps(request["json"])])
        elif request.get("content") is not None:
            args.extend(["-d", str(request["content"])])
        args.append(url)

        start = time.perf_counter()
        try:
            completed = subprocess.run(
                args,
                capture_output=True,
                timeout=self.timeout + 5.0,
                check=False,
            )
        except FileNotFoundError:
            return ProbeResponse(
                error="curl binary not found",
                error_type="connection",
                request_url=url,
                request_method=str(request["method"]),
            )
        except subprocess.TimeoutExpired as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return ProbeResponse(
                elapsed_ms=elapsed_ms,
                error=str(exc) or "curl timed out",
                error_type="timeout",
                request_url=url,
                request_method=str(request["method"]),
            )

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        raw = completed.stdout or b""
        # Enforce response size limit on curl output too
        raw = raw[: self.max_response_bytes]
        status_code: int | None = None
        headers: dict[str, str] = {}
        body = raw
        if raw.startswith(b"HTTP/"):
            header_blob, _, body = raw.partition(b"\r\n\r\n")
            lines = header_blob.split(b"\r\n")
            if lines:
                status_parts = lines[0].decode("iso-8859-1", errors="replace").split()
                if len(status_parts) >= 2 and status_parts[1].isdigit():
                    status_code = int(status_parts[1])
            for line in lines[1:]:
                if b":" not in line:
                    continue
                name, value = line.split(b":", 1)
                headers[name.decode("iso-8859-1", errors="replace").lower()] = value.decode(
                    "iso-8859-1", errors="replace"
                ).strip()

        text = body[: self.max_response_bytes].decode("utf-8", errors="replace")
        if not raw:
            error = (completed.stderr or b"").decode("utf-8", errors="replace").strip()
            return ProbeResponse(
                elapsed_ms=elapsed_ms,
                error=error or f"curl exited with status {completed.returncode}",
                error_type="http",
                request_url=url,
                request_method=str(request["method"]),
            )

        return ProbeResponse(
            status_code=status_code,
            headers=headers,
            text=text,
            content_length=len(body),
            elapsed_ms=elapsed_ms,
            request_url=url,
            request_method=str(request["method"]),
            response_hash=_sha256(text),
        )

    def send(self, claim: ExploitClaim, payload: str) -> ProbeResponse:
        if claim.injection_point in {InjectionPoint.HTTP_HEADER, InjectionPoint.URL_PATH}:
            use_curl = self.header_backend == "curl" or (
                self.header_backend == "auto" and shutil.which("curl") is not None
            )
            if use_curl:
                return self._send_curl(claim, payload)

        request = self.build_request(claim, payload)
        start = time.perf_counter()
        try:
            with httpx.Client(
                timeout=self.timeout,
                follow_redirects=self.follow_redirects,
                verify=self.verify_tls,
            ) as client:
                response = client.request(**request)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            raw = response.content[: self.max_response_bytes]
            text = raw.decode(response.encoding or "utf-8", errors="replace")
            return ProbeResponse(
                status_code=response.status_code,
                headers={k.lower(): v for k, v in response.headers.items()},
                text=text,
                content_length=len(raw),
                elapsed_ms=elapsed_ms,
                request_url=str(response.request.url),
                request_method=response.request.method,
                response_hash=_sha256(text),
            )
        except httpx.TimeoutException as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return ProbeResponse(
                elapsed_ms=elapsed_ms,
                error=str(exc) or "request timed out",
                error_type="timeout",
                request_url=request["url"],
                request_method=request["method"],
            )
        except httpx.ConnectError as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return ProbeResponse(
                elapsed_ms=elapsed_ms,
                error=str(exc) or "connection failed",
                error_type="connection",
                request_url=request["url"],
                request_method=request["method"],
            )
        except httpx.HTTPError as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return ProbeResponse(
                elapsed_ms=elapsed_ms,
                error=str(exc) or "HTTP error",
                error_type="http",
                request_url=request["url"],
                request_method=request["method"],
            )
        except Exception as exc:  # pragma: no cover - defensive
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return ProbeResponse(
                elapsed_ms=elapsed_ms,
                error=f"{type(exc).__name__}: {exc}",
                error_type="unexpected",
                request_url=request["url"],
                request_method=request["method"],
            )
