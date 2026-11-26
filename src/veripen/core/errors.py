"""VeriPen exception hierarchy."""

from __future__ import annotations


class VeriPenError(Exception):
    """Base class for VeriPen errors."""


class CanaryLeakError(VeriPenError):
    """The expected canary sum appeared in the request payload."""


class OracleConfigurationError(VeriPenError):
    """The oracle was misconfigured or received an invalid claim."""


class PlannerError(VeriPenError):
    """The planner could not produce a valid claim."""


class ProbeError(VeriPenError):
    """The HTTP probe failed before a verdict could be formed."""


class TargetError(VeriPenError):
    """A target container could not be started or reached."""
