"""Tests for reporters/console.py."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from policy_dq.models import Finding, Severity, ValidationReport
from policy_dq.reporters.console import render

# ---------------------------------------------------------------------------
# Hypothesis strategy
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


# ---------------------------------------------------------------------------
# Helper builders
# ---------------------------------------------------------------------------


def _report(findings: list[Finding], total_records: int = 10) -> ValidationReport:
    return ValidationReport(
        dataset_path="data/sample.csv",
        policy_name="test-policy",
        total_records=total_records,
        findings=findings,
    )


def _finding(
    rule_name: str = "my_rule",
    field: str | None = "col_a",
    record_index: int | None = 3,
    message: str = "value is bad",
    severity: Severity = Severity.error,
) -> Finding:
    return Finding(
        rule_name=rule_name,
        field=field,
        record_index=record_index,
        message=message,
        severity=severity,
    )


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


def test_empty_findings_all_checks_passed():
    output = render(_report([]))
    assert "All checks passed" in output
    assert "data/sample.csv" in output
    assert "10" in output
    assert "Findings: 0" in output


def test_single_error_finding():
    f = _finding(
        severity=Severity.error,
        rule_name="null_check",
        field="age",
        record_index=5,
        message="must not be null",
    )
    output = render(_report([f]))
    assert "[ERROR]" in output
    assert "null_check" in output
    assert "age" in output
    assert "record #5" in output
    assert "must not be null" in output


def test_single_warning_finding():
    f = _finding(severity=Severity.warning)
    output = render(_report([f]))
    assert "[WARNING]" in output


def test_single_info_finding():
    f = _finding(severity=Severity.info)
    output = render(_report([f]))
    assert "[INFO]" in output


def test_mixed_severities_order():
    findings = [
        _finding(severity=Severity.info, rule_name="info_rule", record_index=0),
        _finding(severity=Severity.warning, rule_name="warn_rule", record_index=1),
        _finding(severity=Severity.error, rule_name="err_rule", record_index=2),
    ]
    output = render(_report(findings))
    err_pos = output.index("[ERROR]")
    warn_pos = output.index("[WARNING]")
    info_pos = output.index("[INFO]")
    assert err_pos < warn_pos < info_pos


def test_field_none_shows_dash():
    f = _finding(field=None)
    output = render(_report([f]))
    # The field slot should be a bare "-"
    assert " | - | " in output


def test_record_index_none_shows_dash():
    f = _finding(record_index=None)
    output = render(_report([f]))
    # The record slot should be a bare "-"
    assert " | - |" in output or output.endswith(" | -")


def test_dataset_path_in_summary():
    report = ValidationReport(
        dataset_path="path/to/my_data.csv",
        policy_name="p",
        total_records=5,
        findings=[],
    )
    first_line = render(report).splitlines()[0]
    assert "path/to/my_data.csv" in first_line


def test_record_count_in_summary():
    report = ValidationReport(
        dataset_path="d.csv",
        policy_name="p",
        total_records=42,
        findings=[],
    )
    first_line = render(report).splitlines()[0]
    assert "42" in first_line


def test_finding_count_in_summary():
    findings = [_finding(), _finding(severity=Severity.warning)]
    output = render(_report(findings))
    first_line = output.splitlines()[0]
    assert "Findings: 2" in first_line


# ---------------------------------------------------------------------------
# Property test — Property 19
# ---------------------------------------------------------------------------


# **Validates: Requirements 12.1, 12.2**
@given(findings=st.lists(st_finding(), min_size=1, max_size=10))
@settings(max_examples=200)
def test_console_reporter_contains_required_fields(findings):
    # Feature: policy-dq, Property 19: Console reporter contains required fields
    report = ValidationReport(
        dataset_path="data/test.csv",
        policy_name="test-policy",
        total_records=len(findings),
        findings=findings,
    )
    output = render(report)
    # Summary fields present
    assert "data/test.csv" in output
    assert str(len(findings)) in output
    # Each finding's details present
    for f in findings:
        assert f.rule_name in output
        assert f.message in output
        assert f.severity.value.upper() in output
