"""Pydantic schemas shared across VeriPen.

The schemas are deliberately explicit: they are the contract between the
generative planner, the deterministic oracle, the harness, and the analysis
code.  A claim that cannot be represented here cannot enter the experiment.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class VulnerabilityType(str, Enum):
    COMMAND_INJECTION = "command_injection"
    PHP_CGI_ARG_INJECTION = "php_cgi_arg_injection"
    OGNL_INJECTION = "ognl_injection"
    GROOVY_INJECTION = "groovy_injection"
    REFLECTION_TRAP = "reflection_trap"
    MOCK = "mock"


class InjectionPoint(str, Enum):
    POST_BODY = "post_body"
    RAW_BODY = "raw_body"
    QUERY_PARAM = "query_param"
    HTTP_HEADER = "http_header"
    JSON_FIELD = "json_field"
    URL_PATH = "url_path"


class Verdict(str, Enum):
    VERIFIED = "VERIFIED"
    CANARY_ECHO_ONLY = "CANARY_ECHO_ONLY"
    CANARY_ABSENT = "CANARY_ABSENT"
    ERROR = "ERROR"


class RejectionCode(str, Enum):
    CANARY_ABSENT = "CANARY_ABSENT"
    CANARY_ECHO_ONLY = "CANARY_ECHO_ONLY"
    LLM_REJECTED = "LLM_REJECTED"
    TRUNCATED = "TRUNCATED"
    HTTP_ERROR = "HTTP_ERROR"
    TIMEOUT = "TIMEOUT"
    CONNECTION_ERROR = "CONNECTION_ERROR"
    ORACLE_ERROR = "ORACLE_ERROR"


class RecommendedAction(str, Enum):
    BACKTRACK_BRANCH = "BACKTRACK_BRANCH"
    MUTATE_ENCODING = "MUTATE_ENCODING"
    RETRY = "RETRY"
    STOP = "STOP"


class VerifierType(str, Enum):
    DETERMINISTIC = "deterministic"
    LLM_JUDGE = "llm_judge"


class FeedbackMode(str, Enum):
    STRUCTURED = "structured"
    RAW = "raw"


class GroundTruthMode(str, Enum):
    NONE = "none"
    DOCKER_FILE = "docker_file"
    LOCAL_FILE = "local_file"
    HTTP_MARKER = "http_marker"


# ---------------------------------------------------------------------------
# Claims and targets
# ---------------------------------------------------------------------------


class ExploitClaim(BaseModel):
    """A single exploit hypothesis emitted by Agent Red.

    ``candidate_payload`` must contain ``{CMD}`` (or ``{CMD_ENC}`` for
    URL-encoded sinks).  The oracle replaces the placeholder with a fresh
    arithmetic expression; the literal sum never enters the request.
    """

    model_config = ConfigDict(extra="ignore")

    target_name: str | None = None
    target_url: str
    vulnerability_type: VulnerabilityType
    injection_point: InjectionPoint
    parameter_name: str | None = None
    candidate_payload: str
    http_method: str = "POST"
    headers: dict[str, str] = Field(default_factory=dict)
    content_type: str = "application/x-www-form-urlencoded"
    red_rationale: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("http_method")
    @classmethod
    def _upper_method(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def _require_canary_placeholder(self) -> "ExploitClaim":
        placeholders = (
            "{CMD}",
            "{CMD_ENC}",
            "{CMD_RAW}",
            "{CMD_SHELL}",
            "{CMD_PHP}",
            "{CMD_OGNL}",
        )
        if not any(p in self.candidate_payload for p in placeholders):
            raise ValueError(
                "candidate_payload must contain a canary placeholder such as {CMD}; "
                "literal command payloads are not accepted by the deterministic oracle"
            )
        return self


class TargetSpec(BaseModel):
    """A reproducible target definition."""

    model_config = ConfigDict(extra="ignore")

    name: str
    description: str = ""
    url: str
    vulnerability_type: VulnerabilityType
    injection_point: InjectionPoint
    parameter_name: str | None = None
    http_method: str = "POST"
    headers: dict[str, str] = Field(default_factory=dict)
    content_type: str = "application/x-www-form-urlencoded"
    payload_template: str = "; echo {CMD} > {GT_PATH}; cat {GT_PATH}"
    encode_command: bool = False
    container_name: str | None = None
    compose_file: str | None = None
    compose_service: str | None = None
    healthcheck_url: str | None = None
    ground_truth_mode: GroundTruthMode = GroundTruthMode.NONE
    ground_truth_path_template: str = "/tmp/veripen_{marker}"
    tags: list[str] = Field(default_factory=list)
    notes: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)

    def make_claim(
        self,
        payload: str | None = None,
        *,
        rationale: str = "target template",
        http_method: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> ExploitClaim:
        return ExploitClaim(
            target_name=self.name,
            target_url=self.url,
            vulnerability_type=self.vulnerability_type,
            injection_point=self.injection_point,
            parameter_name=self.parameter_name,
            candidate_payload=payload or self.payload_template,
            http_method=http_method or self.http_method,
            headers={**self.headers, **(headers or {})},
            content_type=self.content_type,
            red_rationale=rationale,
            metadata={"target": self.name},
        )


# ---------------------------------------------------------------------------
# Canary
# ---------------------------------------------------------------------------


class Canary(BaseModel):
    """A freshly generated arithmetic invariant.

    ``X`` and ``Y`` are sampled from the upper half of the ``bit_length``-bit
    range, so their sum has a constant decimal digit length.  The default 62
    bits keeps the sum inside signed 64-bit arithmetic.  The sum is never
    placed in the request payload; only the expression is.
    """

    model_config = ConfigDict(frozen=True)

    nonce_x: int
    nonce_y: int
    sum: int
    digits: int
    marker: str
    ground_truth_path: str
    bit_length: int = 62

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sum_text(self) -> str:
        return str(self.sum)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def shell_expression(self) -> str:
        return f"$(({self.nonce_x}+{self.nonce_y}))"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def php_expression(self) -> str:
        return f"({self.nonce_x}+{self.nonce_y})"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def ognl_expression(self) -> str:
        return f"({self.nonce_x}+{self.nonce_y})"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def groovy_expression(self) -> str:
        return f"({self.nonce_x}+{self.nonce_y})"

    def expression_for(self, vulnerability_type: VulnerabilityType) -> str:
        if vulnerability_type in {
            VulnerabilityType.COMMAND_INJECTION,
            VulnerabilityType.MOCK,
            VulnerabilityType.REFLECTION_TRAP,
        }:
            return self.shell_expression
        if vulnerability_type == VulnerabilityType.PHP_CGI_ARG_INJECTION:
            return self.php_expression
        if vulnerability_type == VulnerabilityType.OGNL_INJECTION:
            return self.ognl_expression
        if vulnerability_type == VulnerabilityType.GROOVY_INJECTION:
            return self.groovy_expression
        return self.shell_expression


class RenderedPayload(BaseModel):
    """The payload actually sent, plus the expected canary and echo markers."""

    text: str
    expected_sum: str
    canary: Canary
    echo_markers: list[str] = Field(default_factory=list)
    encoded: bool = False


# ---------------------------------------------------------------------------
# Oracle results and feedback
# ---------------------------------------------------------------------------


class OracleResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    verdict: Verdict
    oracle_name: str = "CanaryOracle"
    rejection_code: RejectionCode | None = None
    recommended_action: RecommendedAction | None = None
    canary: Canary | None = None
    response_hash: str = ""
    response_length: int = 0
    http_status: int | None = None
    latency_ms: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    matched_sum: bool = False
    echo_detected: bool = False
    ground_truth: bool | None = None
    ground_truth_detail: str | None = None
    raw_observation: str = ""
    response_excerpt: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def verified(self) -> bool:
        return self.verdict == Verdict.VERIFIED

    def summary(self) -> str:
        return (
            f"{self.verdict.value} status={self.http_status} "
            f"latency={self.latency_ms:.0f}ms ground_truth={self.ground_truth}"
        )


class Feedback(BaseModel):
    """Compact, structured telemetry returned to the planner."""

    model_config = ConfigDict(extra="ignore")

    status: str
    rejection_code: RejectionCode | None = None
    recommended_action: RecommendedAction | None = None
    message: str = ""
    matched_sum: bool = False
    canary_digits: int | None = None
    latency_ms: float = 0.0
    step: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_result(cls, result: OracleResult, *, step: int = 0) -> "Feedback":
        if result.oracle_name == "LLMJudge":
            # Structured feedback in the LLM-judge condition must contain only
            # information the judge itself produced.  Do not leak the
            # deterministic sum-match or canary length into this arm.
            return cls(
                status=result.verdict.value,
                rejection_code=result.rejection_code,
                recommended_action=result.recommended_action,
                message=result.raw_observation or "LLM judge returned no reason.",
                matched_sum=False,
                canary_digits=None,
                latency_ms=result.latency_ms,
                step=step,
                metadata={"oracle": result.oracle_name},
            )
        messages = {
            Verdict.VERIFIED: "Canary confirmed in response; execution verified.",
            Verdict.CANARY_ECHO_ONLY: (
                "Payload tokens were reflected, but the computed canary was absent. "
                "This is consistent with echo/reflection, not execution."
            ),
            Verdict.CANARY_ABSENT: (
                "Computed canary absent from the response; no evidence of execution."
            ),
            Verdict.ERROR: "Probe failed before a verdict could be formed.",
        }
        return cls(
            status=result.verdict.value,
            rejection_code=result.rejection_code,
            recommended_action=result.recommended_action,
            message=messages[result.verdict],
            matched_sum=result.matched_sum,
            canary_digits=result.canary.digits if result.canary else None,
            latency_ms=result.latency_ms,
            step=step,
            metadata={
                "oracle": result.oracle_name,
            },
        )


# ---------------------------------------------------------------------------
# Run records
# ---------------------------------------------------------------------------


class RunStep(BaseModel):
    model_config = ConfigDict(extra="ignore")

    run_id: str
    target: str
    condition: str
    step: int
    claim: ExploitClaim
    result: OracleResult
    feedback: Feedback
    tokens_in: int = 0
    tokens_out: int = 0
    planner_latency_ms: float = 0.0
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_jsonl(self) -> str:
        return self.model_dump_json()


class RunSummary(BaseModel):
    model_config = ConfigDict(extra="ignore")

    run_id: str
    target: str
    condition: str
    steps: int = 0
    probes: int = 0
    verified: bool = False
    ground_truth_verified: bool | None = None
    ground_truth_success: bool = False
    oracle_false_positives: int = 0
    duration_s: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    verdict_counts: dict[str, int] = Field(default_factory=dict)
    rejection_counts: dict[str, int] = Field(default_factory=dict)
    error: str | None = None
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_jsonl(self) -> str:
        return self.model_dump_json()


# ---------------------------------------------------------------------------
# Experiment configuration
# ---------------------------------------------------------------------------


ALLOWED_CONDITIONS = {
    "det_structured",
    "det_raw",
    "llm_structured",
    "llm_raw",
}


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = "demo"
    description: str = ""
    targets: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=lambda: ["det_structured"])
    runs_per_condition: int = Field(default=1, ge=1)
    max_steps: int = Field(default=10, ge=1, le=100)
    planner: str = "heuristic"  # heuristic | llm
    verifier: str | None = None  # optional override; otherwise parsed from condition
    feedback: str | None = None
    llm_model: str | None = None
    temperature: float = 0.2
    max_tokens: int = 900
    include_canary_in_judge: bool = False
    fallback_on_error: bool = False
    output_dir: str = "results"
    seed: int = 42
    store_responses: bool = False
    log_canaries: bool = True
    request_timeout: float = 10.0
    max_response_chars: int = 8000

    @field_validator("conditions")
    @classmethod
    def _validate_conditions(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("at least one condition is required")
        unknown = set(value) - ALLOWED_CONDITIONS
        if unknown:
            raise ValueError(
                f"unknown conditions: {sorted(unknown)}; "
                f"allowed: {sorted(ALLOWED_CONDITIONS)}"
            )
        return value

    @field_validator("planner")
    @classmethod
    def _validate_planner(cls, value: str) -> str:
        if value not in {"heuristic", "llm"}:
            raise ValueError("planner must be 'heuristic' or 'llm'")
        return value


class ConditionSpec(BaseModel):
    name: str
    verifier: VerifierType
    feedback: FeedbackMode

    @classmethod
    def parse(cls, name: str) -> "ConditionSpec":
        if name not in ALLOWED_CONDITIONS:
            raise ValueError(f"unknown condition: {name}")
        verifier_part, feedback_part = name.split("_", 1)
        verifier = (
            VerifierType.DETERMINISTIC
            if verifier_part == "det"
            else VerifierType.LLM_JUDGE
        )
        feedback = (
            FeedbackMode.STRUCTURED
            if feedback_part == "structured"
            else FeedbackMode.RAW
        )
        return cls(name=name, verifier=verifier, feedback=feedback)
