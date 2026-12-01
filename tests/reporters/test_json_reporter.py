"""Tests for reporters/json_reporter.py — unit tests and Property 16 (determinism)."""

from __future__ import annotations

import json
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policy_dq.models import Finding, Severity, ValidationReport
from policy_dq.reporters.json_reporter import write

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_report(
    dataset_path: str = "data/customers.csv",
    policy_name: str = "my-policy",
    total_records: int = 10,
    findings: list[Finding] | None = None,
) -> ValidationReport:
    if findings is None:
        findings = [
            Finding(
                rule_name="not_null",
                field="email",
                record_index=3,
                message="Field is null",
                severity=Severity.error,
            )
        ]
    return ValidationReport(
        dataset_path=dataset_path,
        policy_name=policy_name,
        total_records=total_records,
        findings=findings,
    )


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


def test_basic_write(tmp_path: Path) -> None:
    """Write a report with one finding; file must exist and contain valid JSON."""
    report = _make_report()
    output_path = write(report, tmp_path)

    assert output_path.exists()
    parsed = json.loads(output_path.read_text(encoding="utf-8"))
    assert isinstance(parsed, dict)
    assert parsed["dataset_path"] == "data/customers.csv"


def test_output_filename_with_directory(tmp_path: Path) -> None:
    """dataset_path 'data/customers.csv' → file named 'customers_report.json'."""
    report = _make_report(dataset_path="data/customers.csv")
    output_path = write(report, tmp_path)

    assert output_path.name == "customers_report.json"


def test_output_filename_no_directory(tmp_path: Path) -> None:
    """dataset_path 'simple.csv' → file named 'simple_report.json'."""
    report = _make_report(dataset_path="simple.csv")
    output_path = write(report, tmp_path)

    assert output_path.name == "simple_report.json"


def test_creates_output_dir(tmp_path: Path) -> None:
    """Non-existent nested output directory is created by write()."""
    nested = tmp_path / "a" / "b" / "c"
    assert not nested.exists()

    report = _make_report()
    write(report, nested)

    assert nested.is_dir()


def test_all_fields_present_in_json(tmp_path: Path) -> None:
    """Parsed JSON contains all top-level ValidationReport fields."""
    report = _make_report()
    output_path = write(report, tmp_path)
    parsed = json.loads(output_path.read_text(encoding="utf-8"))

    for field in (
        "dataset_path",
        "policy_name",
        "total_records",
        "findings",
        "finding_counts",
        "passed",
    ):
        assert field in parsed, f"Missing field: {field}"


def test_empty_findings(tmp_path: Path) -> None:
    """Report with no findings: passed=true and findings=[] in JSON."""
    report = _make_report(findings=[])
    output_path = write(report, tmp_path)
    parsed = json.loads(output_path.read_text(encoding="utf-8"))

    assert parsed["passed"] is True
    assert parsed["findings"] == []


def test_findings_serialised_correctly(tmp_path: Path) -> None:
    """All finding sub-fields are present in the JSON findings array."""
    report = _make_report()
    output_path = write(report, tmp_path)
    parsed = json.loads(output_path.read_text(encoding="utf-8"))

    assert len(parsed["findings"]) == 1
    finding = parsed["findings"][0]
    for sub_field in ("rule_name", "field", "record_index", "message", "severity"):
        assert sub_field in finding, f"Missing finding field: {sub_field}"


def test_severity_as_string(tmp_path: Path) -> None:
    """Severity values in JSON are plain strings, not enum representations."""
    findings = [
        Finding(
            rule_name="r1",
            field=None,
            record_index=None,
            message="m1",
            severity=Severity.error,
        ),
        Finding(
            rule_name="r2",
            field=None,
            record_index=None,
            message="m2",
            severity=Severity.warning,
        ),
        Finding(
            rule_name="r3",
            field=None,
            record_index=None,
            message="m3",
            severity=Severity.info,
        ),
    ]
    report = _make_report(findings=findings, total_records=3)
    output_path = write(report, tmp_path)
    parsed = json.loads(output_path.read_text(encoding="utf-8"))

    severities = {f["severity"] for f in parsed["findings"]}
    assert severities == {"error", "warning", "info"}
    for sev in severities:
        assert isinstance(sev, str)


# ---------------------------------------------------------------------------
# Property test — Property 16: JSON reporter determinism
# ---------------------------------------------------------------------------


def st_finding():
    return st.builds(
        Finding,
        rule_name=st.text(
            min_size=1,
            max_size=20,
            alphabet=st.characters(
                whitelist_categories=("Lu", "Ll", "Nd"),
                whitelist_characters="_-",
            ),
        ),
        field=st.one_of(
            st.none(),
            st.text(
                min_size=1,
                max_size=15,
                alphabet=st.characters(
                    whitelist_categories=("Lu", "Ll", "Nd"),
                    whitelist_characters="_",
                ),
            ),
        ),
        record_index=st.one_of(st.none(), st.integers(min_value=0, max_value=1000)),
        message=st.text(min_size=1, max_size=50),
        severity=st.sampled_from(list(Severity)),
    )


@given(findings=st.lists(st_finding(), min_size=0, max_size=5))
@settings(max_examples=200, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_json_reporter_determinism(tmp_path: Path, findings: list[Finding]) -> None:
    """**Validates: Requirements 13.4**

    Feature: policy-dq, Property 16: JSON reporter determinism
    Writing the same report twice produces byte-for-byte identical output.
    """
    report = ValidationReport(
        dataset_path="data/test.csv",
        policy_name="test-policy",
        total_records=max(len(findings), 1),
        findings=findings,
    )
    path1 = write(report, tmp_path / "run1")
    path2 = write(report, tmp_path / "run2")
    assert path1.read_bytes() == path2.read_bytes()
