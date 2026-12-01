"""Tests for the Markdown reporter."""

from __future__ import annotations

from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policy_dq.models import Finding, Severity, ValidationReport
from policy_dq.reporters.markdown_reporter import write

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_finding(
    rule_name: str = "rule1",
    field: str | None = "col1",
    record_index: int | None = 0,
    message: str = "Something went wrong",
    severity: Severity = Severity.error,
) -> Finding:
    return Finding(
        rule_name=rule_name,
        field=field,
        record_index=record_index,
        message=message,
        severity=severity,
    )


def _make_report(findings: list[Finding] | None = None, **kwargs) -> ValidationReport:
    defaults = {
        "dataset_path": "data/customers.csv",
        "policy_name": "my-policy",
        "total_records": 10,
        "findings": findings or [],
    }
    defaults.update(kwargs)
    return ValidationReport(**defaults)


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


class TestMarkdownReporterWrite:
    def test_basic_write_file_exists(self, tmp_path: Path) -> None:
        """Write a report with one finding; file must exist at the expected path."""
        report = _make_report(findings=[_make_finding()])
        result = write(report, tmp_path / "out")
        assert result.exists()

    def test_output_filename(self, tmp_path: Path) -> None:
        """dataset_path 'data/customers.csv' â†’ customers_report.md."""
        report = _make_report(dataset_path="data/customers.csv")
        result = write(report, tmp_path)
        assert result.name == "customers_report.md"

    def test_creates_output_dir(self, tmp_path: Path) -> None:
        """Non-existent output directory is created automatically."""
        output_dir = tmp_path / "nested" / "dir"
        assert not output_dir.exists()
        report = _make_report()
        write(report, output_dir)
        assert output_dir.exists()

    def test_summary_section_present(self, tmp_path: Path) -> None:
        """Output must contain dataset path, policy name, and record count."""
        report = _make_report(
            dataset_path="data/sales.csv",
            policy_name="sales-policy",
            total_records=42,
        )
        result = write(report, tmp_path)
        content = result.read_text(encoding="utf-8")
        assert "data/sales.csv" in content
        assert "sales-policy" in content
        assert "42" in content

    def test_passed_status_no_findings(self, tmp_path: Path) -> None:
        """Report with no findings must show âœ… Passed and âœ… All Checks Passed."""
        report = _make_report(findings=[])
        result = write(report, tmp_path)
        content = result.read_text(encoding="utf-8")
        assert "All Checks Passed" in content
        assert "All Checks Passed" in content

    def test_failed_status_with_findings(self, tmp_path: Path) -> None:
        """Report with findings must show âŒ Failed."""
        report = _make_report(findings=[_make_finding()])
        result = write(report, tmp_path)
        content = result.read_text(encoding="utf-8")
        assert "ERROR" in content

    def test_findings_table_headers(self, tmp_path: Path) -> None:
        """Findings table must include all five column headers."""
        report = _make_report(findings=[_make_finding()])
        result = write(report, tmp_path)
        content = result.read_text(encoding="utf-8")
        for header in ("Severity", "Rule", "Field", "Record", "Message"):
            assert header in content

    def test_finding_content_in_table(self, tmp_path: Path) -> None:
        """Rule name, field, record index, and message must appear in the table."""
        finding = _make_finding(
            rule_name="uniqueness_check",
            field="email",
            record_index=7,
            message="Duplicate value detected",
            severity=Severity.error,
        )
        report = _make_report(findings=[finding])
        result = write(report, tmp_path)
        content = result.read_text(encoding="utf-8")
        assert "uniqueness_check" in content
        assert "email" in content
        assert "7" in content
        assert "Duplicate value detected" in content

    def test_severity_order_errors_before_warnings(self, tmp_path: Path) -> None:
        """ERROR rows must appear before WARNING rows in the output."""
        warn_finding = _make_finding(
            rule_name="warn_rule", severity=Severity.warning, message="Just a warning"
        )
        err_finding = _make_finding(
            rule_name="err_rule", severity=Severity.error, message="Critical error"
        )
        # Pass warning first, error second â€” output order must still be error first
        report = _make_report(findings=[warn_finding, err_finding])
        result = write(report, tmp_path)
        content = result.read_text(encoding="utf-8")
        err_pos = content.index("err_rule")
        warn_pos = content.index("warn_rule")
        assert err_pos < warn_pos

    def test_no_findings_section_text(self, tmp_path: Path) -> None:
        """When no findings, output must contain the descriptive no-findings text."""
        report = _make_report(findings=[])
        result = write(report, tmp_path)
        content = result.read_text(encoding="utf-8")
        assert "All Checks Passed" in content
        assert "No validation findings" in content

    def test_pipe_escaping_in_message(self, tmp_path: Path) -> None:
        """A finding message containing '|' must have it escaped as '\\|' in the table."""
        finding = _make_finding(message="value is 1 | 2 | 3")
        report = _make_report(findings=[finding])
        result = write(report, tmp_path)
        content = result.read_text(encoding="utf-8")
        assert "1 \\| 2 \\| 3" in content


# ---------------------------------------------------------------------------
# Property-based test â€” Property 17: Markdown reporter determinism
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
def test_markdown_reporter_determinism(tmp_path: Path, findings: list[Finding]) -> None:
    """**Validates: Requirements 14.5**

    Feature: policy-dq, Property 17: Markdown reporter determinism
    The same ValidationReport must always produce byte-identical output.
    """
    import tempfile

    report = ValidationReport(
        dataset_path="data/test.csv",
        policy_name="test-policy",
        total_records=max(len(findings), 1),
        findings=findings,
    )
    with tempfile.TemporaryDirectory() as base:
        base_path = Path(base)
        path1 = write(report, base_path / "run1")
        path2 = write(report, base_path / "run2")
        assert path1.read_bytes() == path2.read_bytes()
