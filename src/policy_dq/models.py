"""Core Pydantic data models for policies, rules, datasets, and validation results."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, model_validator


class Severity(str, Enum):
    info = "info"
    warning = "warning"
    error = "error"


SEVERITY_ORDER: list[Severity] = [Severity.error, Severity.warning, Severity.info]


class Rule(BaseModel):
    name: str
    field: str | None = None
    type: (
        str  # "required" | "type_check" | "regex" | "range" | "unique" | "cross_field"
    )
    params: dict = Field(default_factory=dict)
    severity: Severity = Severity.warning


class Policy(BaseModel):
    name: str
    rules: list[Rule]


# Record is a plain type alias — no Pydantic overhead at the record level
Record = dict[str, object]


class Finding(BaseModel):
    rule_name: str
    field: str | None = None
    record_index: int | None = None
    message: str
    severity: Severity


class ValidationReport(BaseModel):
    dataset_path: str
    policy_name: str
    total_records: int
    findings: list[Finding]
    finding_counts: dict[str, int] = Field(default_factory=dict)
    passed: bool = False

    @model_validator(mode="before")
    @classmethod
    def _derive_fields(cls, data: dict) -> dict:
        findings = data.get("findings", [])

        # Support both Finding objects and raw dicts (e.g. during JSON deserialisation)
        def get_sev(f: object) -> str | None:
            if isinstance(f, dict):
                return f.get("severity")
            sev = getattr(f, "severity", None)
            if sev is None:
                return None
            return sev.value if hasattr(sev, "value") else sev

        data["passed"] = len(findings) == 0
        data["finding_counts"] = {
            s.value: sum(1 for f in findings if get_sev(f) == s.value) for s in Severity
        }
        return data
