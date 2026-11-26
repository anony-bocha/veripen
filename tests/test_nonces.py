import pytest

from veripen.core.nonces import (
    assert_no_canary_leak,
    generate_canary,
    render_payload,
)
from veripen.core.schemas import Canary, VulnerabilityType


def test_canary_digit_length_is_constant():
    for _ in range(50):
        canary = generate_canary()
        assert canary.digits == 19
        assert len(str(canary.sum)) == 19
        assert 1 << 62 <= canary.sum <= (1 << 63) - 2
        assert canary.sum < 1 << 63
        assert canary.nonce_x >= 1 << 61
        assert canary.nonce_y >= 1 << 61


def test_shell_expression_computes_sum():
    canary = generate_canary()
    assert canary.shell_expression == f"$(({canary.nonce_x}+{canary.nonce_y}))"
    assert canary.expression_for(VulnerabilityType.COMMAND_INJECTION) == canary.shell_expression
    assert canary.expression_for(VulnerabilityType.PHP_CGI_ARG_INJECTION) == canary.php_expression


def test_render_never_contains_literal_sum():
    canary = generate_canary()
    rendered = render_payload(
        "; echo {CMD} > {GT_PATH}; cat {GT_PATH}",
        canary,
        VulnerabilityType.COMMAND_INJECTION,
    )
    assert rendered.expected_sum == str(canary.sum)
    assert str(canary.sum) not in rendered.text
    assert canary.shell_expression in rendered.text
    assert canary.ground_truth_path in rendered.text


def test_render_shell_placeholder_uses_shell_syntax():
    canary = generate_canary()
    rendered = render_payload(
        "#cmd='echo {CMD_SHELL} > {GT_PATH}; cat {GT_PATH}'",
        canary,
        VulnerabilityType.OGNL_INJECTION,
    )
    assert canary.shell_expression in rendered.text
    assert "{CMD_SHELL}" not in rendered.text
    assert str(canary.sum) not in rendered.text


def test_render_encoded_payload():
    canary = generate_canary()
    rendered = render_payload(
        "get[]={CMD}&path={GT_PATH}",
        canary,
        VulnerabilityType.COMMAND_INJECTION,
        encode=True,
    )
    assert str(canary.sum) not in rendered.text
    assert "%24%28%28" in rendered.text
    assert canary.shell_expression not in rendered.text


def test_leak_guard_rejects_literal_sum():
    canary = generate_canary()
    with pytest.raises(Exception):
        assert_no_canary_leak(f"prefix {canary.sum} suffix", canary)


def test_canary_is_frozen():
    canary = generate_canary()
    with pytest.raises(Exception):
        canary.sum = 1  # type: ignore[misc]


def test_custom_marker():
    canary = generate_canary(marker="deadbeef")
    assert canary.marker == "deadbeef"
    assert canary.ground_truth_path == "/tmp/veripen_deadbeef"
