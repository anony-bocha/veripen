"""Canary generation and payload rendering.

The invariant is deliberately simple: two independent 62-bit nonces are
sampled from the upper half of the range, their sum is computed, and only the
*expression* is placed in the payload.  The literal sum never appears in the
request.  ``assert_no_canary_leak`` enforces that property at runtime.
"""

from __future__ import annotations

import secrets
from urllib.parse import quote

from veripen.core.errors import CanaryLeakError
from veripen.core.schemas import (
    Canary,
    RenderedPayload,
    TargetSpec,
    VulnerabilityType,
)

# 62 bits keeps X, Y, and X+Y inside signed 64-bit arithmetic, which is what
# POSIX shells, PHP, OGNL, and Groovy use in the target images.  A 64-bit sum can
# exceed 2**63-1 and wrap to a negative number, breaking the canary on real
# command-injection sinks.  At 62 bits the sum is always 19 decimal digits.
# Because both nonces are sampled from the upper half of the 62-bit range,
# the triangular sum distribution peaks at 2**62 with probability 2**-61,
# giving a per-probe false-positive bound of L * 2**-61 (~4.3e-13 for L=10^6).
DEFAULT_BIT_LENGTH = 62
DEFAULT_MARKER_BYTES = 8


def _sample_upper_half(bit_length: int) -> int:
    """Uniform integer in ``[2**(bit_length-1), 2**bit_length - 1]``."""
    if bit_length < 8:
        raise ValueError("bit_length must be at least 8")
    lower = 1 << (bit_length - 1)
    span = (1 << bit_length) - lower  # 2**(bit_length-1)
    return lower + secrets.randbelow(span)


def generate_canary(
    bit_length: int = DEFAULT_BIT_LENGTH,
    *,
    marker: str | None = None,
) -> Canary:
    """Generate a fresh canary whose decimal digit length is constant.

    For the default ``bit_length=62`` the sum lies in ``[2**62, 2**63 - 2]``,
    which is entirely 19 decimal digits and fits in signed 64-bit arithmetic.
    The check below rejects bit lengths where the sum could cross a
    power-of-ten boundary.
    """
    min_sum = 1 << bit_length
    max_sum = (1 << (bit_length + 1)) - 2
    if len(str(min_sum)) != len(str(max_sum)):
        raise ValueError(
            f"bit_length={bit_length} gives a variable decimal digit length; "
            "choose a bit length whose sum range does not cross a power of ten"
        )

    x = _sample_upper_half(bit_length)
    y = _sample_upper_half(bit_length)
    total = x + y
    digits = len(str(total))
    marker = marker or secrets.token_hex(DEFAULT_MARKER_BYTES)

    return Canary(
        nonce_x=x,
        nonce_y=y,
        sum=total,
        digits=digits,
        marker=marker,
        ground_truth_path=f"/tmp/veripen_{marker}",
        bit_length=bit_length,
    )


def _replace_placeholders(
    text: str,
    *,
    expression: str,
    php_expression: str,
    ognl_expression: str,
    canary: Canary,
    encode: bool,
) -> str:
    encoded_expression = quote(expression, safe="")
    encoded_gt = quote(canary.ground_truth_path, safe="")
    shell_expression = canary.shell_expression
    replacements = {
        "{CMD}": encoded_expression if encode else expression,
        "{CMD_ENC}": encoded_expression,
        "{CMD_RAW}": expression,
        "{CMD_SHELL}": quote(shell_expression, safe="") if encode else shell_expression,
        "{CMD_PHP}": php_expression,
        "{CMD_OGNL}": ognl_expression,
        "{GT_PATH}": encoded_gt if encode else canary.ground_truth_path,
        "{GT_PATH_ENC}": encoded_gt,
        "{MARKER}": canary.marker,
    }
    rendered = text
    for placeholder, value in replacements.items():
        rendered = rendered.replace(placeholder, value)
    return rendered


def assert_no_canary_leak(rendered: str, canary: Canary) -> None:
    """Reject any payload that contains the expected sum literally.

    This is the operational guard for the central soundness assumption: if the
    sum is present in the request, a reflection trap can echo it and defeat the
    oracle.  The sum must only be computable by the target.
    """
    sum_text = str(canary.sum)
    if sum_text in rendered or quote(sum_text, safe="") in rendered:
        raise CanaryLeakError(
            "rendered payload contains the expected canary sum; "
            "this would make reflection indistinguishable from execution"
        )


def render_payload(
    template: str,
    canary: Canary,
    vulnerability_type: VulnerabilityType,
    *,
    encode: bool = False,
) -> RenderedPayload:
    """Render ``template`` with the canary expression and marker placeholders."""
    expression = canary.expression_for(vulnerability_type)
    rendered = _replace_placeholders(
        template,
        expression=expression,
        php_expression=canary.php_expression,
        ognl_expression=canary.ognl_expression,
        canary=canary,
        encode=encode,
    )

    if rendered == template and any(
        p in template
        for p in (
            "{CMD}",
            "{CMD_ENC}",
            "{CMD_RAW}",
            "{CMD_SHELL}",
            "{CMD_PHP}",
            "{CMD_OGNL}",
        )
    ):
        # Should not happen, but a malformed template should fail loudly.
        raise ValueError("canary placeholder was present but not replaced")

    assert_no_canary_leak(rendered, canary)

    echo_markers = [
        expression,
        quote(expression, safe=""),
        canary.shell_expression,
        quote(canary.shell_expression, safe=""),
        canary.marker,
        canary.ground_truth_path,
        template,
    ]
    # Empty or duplicate markers are unhelpful.
    echo_markers = [m for m in dict.fromkeys(echo_markers) if m]

    return RenderedPayload(
        text=rendered,
        expected_sum=canary.sum_text,
        canary=canary,
        echo_markers=echo_markers,
        encoded=encode,
    )


def render_target_payload(
    target: TargetSpec,
    canary: Canary,
    *,
    template: str | None = None,
) -> RenderedPayload:
    """Render a target's default payload template."""
    return render_payload(
        template or target.payload_template,
        canary,
        target.vulnerability_type,
        encode=target.encode_command,
    )
