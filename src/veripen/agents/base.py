"""Agent interfaces.

Agent Red emits :class:`ExploitClaim` objects.  Agent Blue is not an agent in
the LLM sense; it is the deterministic oracle in ``veripen.oracles``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from veripen.core.schemas import ExploitClaim, Feedback, TargetSpec


class BasePlanner(ABC):
    """Minimal planner interface used by the harness."""

    name: str = "base"

    def __init__(self, target: TargetSpec) -> None:
        self.target = target
        self.history: list[dict[str, Any]] = []
        self.tokens_in = 0
        self.tokens_out = 0
        self.last_latency_ms = 0.0

    @abstractmethod
    def propose(self) -> ExploitClaim:
        """Return the next exploit claim."""

    def update(self, feedback: Feedback | str) -> None:
        """Consume verifier feedback after a probe."""
        record = (
            feedback.model_dump(exclude_none=True)
            if isinstance(feedback, Feedback)
            else feedback
        )
        if self.history and self.history[-1].get("feedback") is None:
            self.history[-1]["feedback"] = record
        else:
            self.history.append({"claim": None, "feedback": record})

    def reset(self) -> None:
        self.history.clear()
        self.tokens_in = 0
        self.tokens_out = 0
        self.last_latency_ms = 0.0
