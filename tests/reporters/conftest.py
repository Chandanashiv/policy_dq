"""Shared fixtures for reporter tests."""

from __future__ import annotations

import pytest

from policy_dq.models import Finding, Severity, ValidationReport


@pytest.fixture()
def empty_report() -> ValidationReport:
    """A ValidationReport with no findings (passed=True)."""
    return ValidationReport(
        dataset_path="data/sample.csv",
        policy_name="sample-policy",
        total_records=10,
        findings=[],
    )


@pytest.fixture()
def report_with_findings() -> ValidationReport:
    """A ValidationReport containing one error and one warning finding."""
    return ValidationReport(
        dataset_path="data/sample.csv",
        policy_name="sample-policy",
        total_records=10,
        findings=[
            Finding(
                rule_name="id_required",
                field="id",
                record_index=0,
                message="Required field 'id' is missing or empty.",
                severity=Severity.error,
            ),
            Finding(
                rule_name="age_range",
                field="age",
                record_index=2,
                message="Field 'age' value 200.0 exceeds maximum 150.",
                severity=Severity.warning,
            ),
        ],
    )
