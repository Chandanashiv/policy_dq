"""CLI integration tests for policy-dq validate and summarize commands.

Uses Typer's CliRunner so no subprocess is spawned.
Covers: Req 15.1-15.8 (validate) and Req 16.1-16.4 (summarize).
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from policy_dq.cli import app

runner = CliRunner()

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _csv(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def _policy(path: Path, policy_dict: dict) -> Path:
    path.write_text(json.dumps(policy_dict), encoding="utf-8")
    return path


CLEAN_POLICY = {
    "name": "test-policy",
    "rules": [
        {"name": "id_req", "field": "id", "type": "required", "severity": "error"}
    ],
}

WARNING_POLICY = {
    "name": "warn-policy",
    "rules": [
        {
            "name": "age_range",
            "field": "age",
            "type": "range",
            "params": {"min": 0, "max": 150},
            "severity": "warning",
        }
    ],
}

ERROR_POLICY = {
    "name": "err-policy",
    "rules": [
        {"name": "id_req", "field": "id", "type": "required", "severity": "error"}
    ],
}


# ---------------------------------------------------------------------------
# validate â€” success / exit codes
# ---------------------------------------------------------------------------


def test_validate_exit_0_clean_dataset(tmp_path: Path) -> None:
    """Clean dataset â†’ exit 0, console summary printed to stdout (Req 15.3)."""
    csv_file = _csv(tmp_path / "data.csv", "id\n1\n2\n")
    rules_file = _policy(tmp_path / "policy.json", CLEAN_POLICY)
    out_dir = tmp_path / "out"

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
            "--output-dir",
            str(out_dir),
        ],
    )

    assert result.exit_code == 0
    assert "Records: 2" in result.stdout
    assert "Findings: 0" in result.stdout
    assert "All checks passed" in result.stdout


def test_validate_exit_1_findings_at_threshold(tmp_path: Path) -> None:
    """Findings at or above threshold â†’ exit 1 (Req 15.4)."""
    csv_file = _csv(
        tmp_path / "data.csv", "id,name\n,Alice\n2,Bob\n"
    )  # row 0 has empty id
    rules_file = _policy(tmp_path / "policy.json", ERROR_POLICY)
    out_dir = tmp_path / "out"

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
            "--output-dir",
            str(out_dir),
        ],
    )

    assert result.exit_code == 1
    assert "Findings: 1" in result.stdout


def test_validate_exit_0_findings_below_threshold(tmp_path: Path) -> None:
    """Warning findings with error threshold â†’ exit 0 (Req 15.3)."""
    csv_file = _csv(tmp_path / "data.csv", "age\n200\n25\n")
    rules_file = _policy(tmp_path / "policy.json", WARNING_POLICY)
    out_dir = tmp_path / "out"

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
            "--output-dir",
            str(out_dir),
            "--severity-threshold",
            "error",
        ],
    )

    assert result.exit_code == 0
    assert "Findings: 1" in result.stdout


def test_validate_exit_1_severity_threshold_warning(tmp_path: Path) -> None:
    """Warning findings with warning threshold â†’ exit 1 (Req 15.4, 15.5)."""
    csv_file = _csv(tmp_path / "data.csv", "age\n200\n25\n")
    rules_file = _policy(tmp_path / "policy.json", WARNING_POLICY)
    out_dir = tmp_path / "out"

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
            "--output-dir",
            str(out_dir),
            "--severity-threshold",
            "warning",
        ],
    )

    assert result.exit_code == 1


def test_validate_exit_1_severity_threshold_info(tmp_path: Path) -> None:
    """Any finding with info threshold â†’ exit 1 (Req 15.5)."""
    csv_file = _csv(tmp_path / "data.csv", "age\n200\n25\n")
    rules_file = _policy(tmp_path / "policy.json", WARNING_POLICY)
    out_dir = tmp_path / "out"

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
            "--output-dir",
            str(out_dir),
            "--severity-threshold",
            "info",
        ],
    )

    assert result.exit_code == 1


# ---------------------------------------------------------------------------
# validate â€” console summary always printed (Req 15.6)
# ---------------------------------------------------------------------------


def test_validate_console_summary_printed_on_exit_0(tmp_path: Path) -> None:
    """Console summary is on stdout even when validation passes (Req 15.6)."""
    csv_file = _csv(tmp_path / "data.csv", "id\n1\n")
    rules_file = _policy(tmp_path / "policy.json", CLEAN_POLICY)

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
        ],
    )

    assert result.exit_code == 0
    assert str(csv_file) in result.stdout or "data.csv" in result.stdout
    assert "Records:" in result.stdout


def test_validate_console_summary_printed_on_exit_1(tmp_path: Path) -> None:
    """Console summary is on stdout even when findings exceed threshold (Req 15.6)."""
    csv_file = _csv(tmp_path / "data.csv", "id,name\n,Alice\n")  # row 0 has empty id
    rules_file = _policy(tmp_path / "policy.json", ERROR_POLICY)

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
            "--severity-threshold",
            "error",
        ],
    )

    assert result.exit_code == 1
    assert "Findings:" in result.stdout


# ---------------------------------------------------------------------------
# validate â€” error cases â†’ exit 2 (Req 15.7)
# ---------------------------------------------------------------------------


def test_validate_missing_input_file_exits_2(tmp_path: Path) -> None:
    """Missing dataset file â†’ error on stderr, exit 2 (Req 15.7)."""
    rules_file = _policy(tmp_path / "policy.json", CLEAN_POLICY)

    result = runner.invoke(
        app,
        [
            "validate",
            str(tmp_path / "nonexistent.csv"),
            "--rules",
            str(rules_file),
        ],
    )

    assert result.exit_code == 2
    assert result.stderr != "" or result.output != ""


def test_validate_missing_rules_file_exits_2(tmp_path: Path) -> None:
    """Missing rules file â†’ error on stderr, exit 2 (Req 15.7)."""
    csv_file = _csv(tmp_path / "data.csv", "id\n1\n")

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(tmp_path / "nonexistent.json"),
        ],
    )

    assert result.exit_code == 2


def test_validate_invalid_severity_threshold_exits_2(tmp_path: Path) -> None:
    """Invalid --severity-threshold value â†’ error on stderr, exit 2."""
    csv_file = _csv(tmp_path / "data.csv", "id\n1\n")
    rules_file = _policy(tmp_path / "policy.json", CLEAN_POLICY)

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
            "--severity-threshold",
            "critical",
        ],
    )

    assert result.exit_code == 2


# ---------------------------------------------------------------------------
# validate â€” output files written (Req 15.1, 15.2)
# ---------------------------------------------------------------------------


def test_validate_writes_json_and_markdown_reports(tmp_path: Path) -> None:
    """JSON and Markdown reports are written to --output-dir (Req 15.1)."""
    csv_file = _csv(tmp_path / "data.csv", "id\n1\n2\n")
    rules_file = _policy(tmp_path / "policy.json", CLEAN_POLICY)
    out_dir = tmp_path / "reports"

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
            "--output-dir",
            str(out_dir),
        ],
    )

    assert result.exit_code == 0
    assert (out_dir / "data_report.json").exists()
    assert (out_dir / "data_report.md").exists()


def test_validate_default_output_dir_is_cwd(tmp_path: Path, monkeypatch) -> None:
    """Omitting --output-dir writes reports to cwd (Req 15.2)."""
    monkeypatch.chdir(tmp_path)
    csv_file = _csv(tmp_path / "data.csv", "id\n1\n")
    rules_file = _policy(tmp_path / "policy.json", CLEAN_POLICY)

    result = runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
        ],
    )

    assert result.exit_code == 0
    assert (tmp_path / "data_report.json").exists()
    assert (tmp_path / "data_report.md").exists()


def test_validate_no_business_logic_in_cli(tmp_path: Path) -> None:
    """Delegate to api â€” JSON report content is a full ValidationReport (Req 15.8)."""
    csv_file = _csv(tmp_path / "data.csv", "id\n1\n")
    rules_file = _policy(tmp_path / "policy.json", CLEAN_POLICY)
    out_dir = tmp_path / "out"

    runner.invoke(
        app,
        [
            "validate",
            str(csv_file),
            "--rules",
            str(rules_file),
            "--output-dir",
            str(out_dir),
        ],
    )

    report_data = json.loads((out_dir / "data_report.json").read_text(encoding="utf-8"))
    assert "dataset_path" in report_data
    assert "policy_name" in report_data
    assert "findings" in report_data
    assert "passed" in report_data


# ---------------------------------------------------------------------------
# summarize â€” success (Req 16.1, 16.2)
# ---------------------------------------------------------------------------


def _make_report_json(
    path: Path, passed: bool = True, findings: list | None = None
) -> Path:
    """Write a minimal valid ValidationReport JSON file."""
    report = {
        "dataset_path": "data/test.csv",
        "policy_name": "test-policy",
        "total_records": 10,
        "findings": findings or [],
        "finding_counts": {"error": 0, "warning": 0, "info": 0},
        "passed": passed,
    }
    path.write_text(json.dumps(report), encoding="utf-8")
    return path


def test_summarize_valid_report_prints_summary(tmp_path: Path) -> None:
    """Valid JSON report â†’ console summary on stdout, exit 0 (Req 16.1, 16.2)."""
    report_file = _make_report_json(tmp_path / "report.json")

    result = runner.invoke(app, ["summarize", str(report_file)])

    assert result.exit_code == 0
    assert "Records: 10" in result.stdout
    assert "Findings: 0" in result.stdout
    assert "All checks passed" in result.stdout


def test_summarize_report_with_findings(tmp_path: Path) -> None:
    """Report with findings â†’ findings printed to stdout."""
    findings = [
        {
            "rule_name": "id_req",
            "field": "id",
            "record_index": 0,
            "message": "Required field 'id' is missing or empty.",
            "severity": "error",
        }
    ]
    report_file = _make_report_json(
        tmp_path / "report.json", passed=False, findings=findings
    )

    result = runner.invoke(app, ["summarize", str(report_file)])

    assert result.exit_code == 0
    assert "[ERROR]" in result.stdout
    assert "id_req" in result.stdout


# ---------------------------------------------------------------------------
# summarize â€” error cases â†’ exit 2 (Req 16.3, 16.4)
# ---------------------------------------------------------------------------


def test_summarize_missing_file_exits_2(tmp_path: Path) -> None:
    """Missing report file â†’ error on stderr, exit 2 (Req 16.3)."""
    result = runner.invoke(app, ["summarize", str(tmp_path / "nonexistent.json")])

    assert result.exit_code == 2


def test_summarize_malformed_json_exits_2(tmp_path: Path) -> None:
    """Malformed JSON â†’ error on stderr, exit 2 (Req 16.4)."""
    bad_file = tmp_path / "bad.json"
    bad_file.write_text("{not valid json", encoding="utf-8")

    result = runner.invoke(app, ["summarize", str(bad_file)])

    assert result.exit_code == 2


def test_summarize_invalid_schema_exits_2(tmp_path: Path) -> None:
    """Valid JSON but wrong schema â†’ error on stderr, exit 2 (Req 16.4)."""
    bad_file = tmp_path / "wrong.json"
    bad_file.write_text(json.dumps({"foo": "bar"}), encoding="utf-8")

    result = runner.invoke(app, ["summarize", str(bad_file)])

    assert result.exit_code == 2
