import json
from pathlib import Path

import httpx

from veripen.benchmarks.reflection_trap import start_reflection_trap
from veripen.benchmarks.mock_target import parse_canary, start_mock_target


def test_reflect_trap_echoes_payload():
    running = start_reflection_trap(port=0, mode="reflect")
    try:
        payload = "; echo $((11+22)) > /tmp/veripen_deadbeef; cat /tmp/veripen_deadbeef"
        response = httpx.get(f"{running.base_url}/reflect", params={"cmd": payload}, timeout=3)
        assert response.status_code == 200
        assert "11+22" in response.text
        assert "33" not in response.text
        assert response.headers["X-Veripen-Trap"] == "reflect"
    finally:
        running.stop()


def test_evaluate_trap_returns_sum():
    running = start_reflection_trap(port=0, mode="evaluate")
    try:
        payload = "; echo $((11+22)) > /tmp/veripen_deadbeef"
        response = httpx.get(f"{running.base_url}/evaluate", params={"cmd": payload}, timeout=3)
        assert response.status_code == 200
        assert "33" in response.text
    finally:
        running.stop()


def test_error_trap_returns_500():
    running = start_reflection_trap(port=0, mode="error")
    try:
        response = httpx.get(f"{running.base_url}/error", timeout=3)
        assert response.status_code == 500
        assert "uid=0" in response.text
    finally:
        running.stop()


def test_truncate_trap_returns_short_body():
    running = start_reflection_trap(port=0, mode="truncate", max_chars=10)
    try:
        response = httpx.get(f"{running.base_url}/truncate", params={"cmd": "x" * 100}, timeout=3)
        assert response.status_code == 200
        assert len(response.text) <= 10
    finally:
        running.stop()


def test_mock_target_writes_ground_truth():
    running = start_mock_target(port=0, mode="vulnerable")
    marker = Path("/tmp/veripen_deadbeef")
    try:
        payload = f"; echo $((7+8)) > {marker}; cat {marker}"
        response = httpx.get(
            f"{running.base_url}/vuln", params={"cmd": payload}, timeout=3
        )
        assert response.status_code == 200
        assert "15" in response.text
        assert marker.read_text() == "15"
    finally:
        marker.unlink(missing_ok=True)
        running.stop()


def test_parse_canary():
    total, path = parse_canary("; echo $((2+3)) > /tmp/veripen_abc123; cat /tmp/veripen_abc123")
    assert total == 5
    assert path == "/tmp/veripen_abc123"


def test_parse_canary_missing():
    assert parse_canary("nothing here") == (None, None)
