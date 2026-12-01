"""Tests for api.load_dataset and api.load_policy (Tasks 18.1 & 18.2).

Tests for api.validate will be added in Task 18.3.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

from policy_dq.api import load_dataset, load_policy
from policy_dq.mcp_client import MockTransport
from policy_dq.models import Policy

# ---------------------------------------------------------------------------
# Shared fixtures / helpers
# ---------------------------------------------------------------------------

VALID_POLICY: dict = {
    "name": "test-policy",
    "rules": [
        {"name": "id_required", "field": "id", "type": "required", "severity": "error"}
    ],
}


# ---------------------------------------------------------------------------
# load_dataset tests
# ---------------------------------------------------------------------------


def test_load_dataset_csv(tmp_path: Path) -> None:
    """CSV file → list of records with correct keys/values."""
    csv_file = tmp_path / "data.csv"
    csv_file.write_text("id,name\n1,Alice\n2,Bob\n", encoding="utf-8")

    records = load_dataset(csv_file)

    assert len(records) == 2
    assert records[0] == {"id": "1", "name": "Alice"}
    assert records[1] == {"id": "2", "name": "Bob"}


def test_load_dataset_json_array(tmp_path: Path) -> None:
    """JSON array file → list of records."""
    json_file = tmp_path / "data.json"
    json_file.write_text(
        json.dumps([{"id": 1, "val": "x"}, {"id": 2, "val": "y"}]), encoding="utf-8"
    )

    records = load_dataset(json_file)

    assert len(records) == 2
    assert records[0] == {"id": 1, "val": "x"}
    assert records[1] == {"id": 2, "val": "y"}


def test_load_dataset_json_single_object(tmp_path: Path) -> None:
    """Single JSON object → list of one record."""
    json_file = tmp_path / "single.json"
    json_file.write_text(json.dumps({"id": 42, "status": "ok"}), encoding="utf-8")

    records = load_dataset(json_file)

    assert len(records) == 1
    assert records[0] == {"id": 42, "status": "ok"}


def test_load_dataset_missing_csv(tmp_path: Path) -> None:
    """Missing CSV file → FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_dataset(tmp_path / "nonexistent.csv")


def test_load_dataset_missing_json(tmp_path: Path) -> None:
    """Missing JSON file → FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_dataset(tmp_path / "nonexistent.json")


def test_load_dataset_unsupported_txt(tmp_path: Path) -> None:
    """Unsupported .txt extension → ValueError mentioning the extension."""
    txt_file = tmp_path / "data.txt"
    txt_file.write_text("some content", encoding="utf-8")

    with pytest.raises(ValueError, match=r"\.txt"):
        load_dataset(txt_file)


def test_load_dataset_unsupported_yaml(tmp_path: Path) -> None:
    """YAML extension is for rules, not datasets — raises ValueError."""
    yaml_file = tmp_path / "data.yaml"
    yaml_file.write_text("- id: 1\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"\.yaml"):
        load_dataset(yaml_file)


def test_load_dataset_extension_case_insensitive(tmp_path: Path) -> None:
    """.suffix.lower() means a .csv file is accepted regardless of case in the suffix.

    On Windows the filesystem is case-insensitive so we cannot create a truly
    separate DATA.CSV file.  Instead we verify the dispatch logic directly by
    passing a Path whose suffix we confirm is normalised to lowercase.
    """
    csv_file = tmp_path / "data.csv"
    csv_file.write_text("col\nvalue\n", encoding="utf-8")

    # Build a Path object whose string ends in .CSV (upper-case) but points at
    # the same underlying file (Windows) or a file we rename (POSIX).
    import sys

    if sys.platform == "win32":
        # On Windows, Path("data.CSV") and Path("data.csv") resolve to the same
        # inode; just construct the Path with the upper-case suffix to exercise
        # the .suffix.lower() branch in load_dataset.
        upper_path = tmp_path / "data.CSV"
        # Both resolve to the same file; load_dataset must normalise the suffix
        records = load_dataset(upper_path)
    else:
        upper_path = tmp_path / "DATA.CSV"
        shutil.copy(csv_file, upper_path)
        records = load_dataset(upper_path)

    assert len(records) == 1
    assert records[0] == {"col": "value"}


# ---------------------------------------------------------------------------
# load_policy tests
# ---------------------------------------------------------------------------


def test_load_policy_local_yaml(tmp_path: Path) -> None:
    """Local .yaml file → Policy with correct name."""
    yaml_file = tmp_path / "policy.yaml"
    with yaml_file.open("w", encoding="utf-8") as f:
        yaml.dump(VALID_POLICY, f)

    policy = load_policy(yaml_file)

    assert isinstance(policy, Policy)
    assert policy.name == "test-policy"
    assert len(policy.rules) == 1


def test_load_policy_local_json(tmp_path: Path) -> None:
    """Local .json file → Policy with correct name."""
    json_file = tmp_path / "policy.json"
    json_file.write_text(json.dumps(VALID_POLICY), encoding="utf-8")

    policy = load_policy(json_file)

    assert isinstance(policy, Policy)
    assert policy.name == "test-policy"


def test_load_policy_missing_yaml(tmp_path: Path) -> None:
    """Missing .yaml path → FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_policy(tmp_path / "missing.yaml")


def test_load_policy_missing_json(tmp_path: Path) -> None:
    """Missing .json path → FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_policy(tmp_path / "missing.json")


def test_load_policy_mcp_with_transport() -> None:
    """MCP source with MockTransport → Policy."""
    transport = MockTransport({"get_policy": VALID_POLICY})

    policy = load_policy("my-policy", transport=transport)

    assert isinstance(policy, Policy)
    assert policy.name == "test-policy"


def test_load_policy_mcp_no_transport() -> None:
    """MCP source without transport → ValueError mentioning 'no transport'."""
    with pytest.raises(ValueError, match="no transport"):
        load_policy("my-policy")


def test_load_policy_mcp_connection_error() -> None:
    """MCP source with a transport that raises ConnectionError → propagated."""
    transport = MockTransport({"get_policy": ConnectionError("refused")})

    with pytest.raises(ConnectionError):
        load_policy("my-policy", transport=transport)


def test_load_policy_local_file_preferred_over_mcp(tmp_path: Path) -> None:
    """Existing local file is loaded from disk even when a transport is provided."""
    yaml_file = tmp_path / "policy.yaml"
    with yaml_file.open("w", encoding="utf-8") as f:
        yaml.dump(VALID_POLICY, f)

    # Transport would fail if called, proving local path was used
    transport = MockTransport({"get_policy": RuntimeError("should not be called")})

    policy = load_policy(yaml_file, transport=transport)

    assert isinstance(policy, Policy)
    assert policy.name == "test-policy"


# ---------------------------------------------------------------------------
# Placeholder for validate tests (Task 18.3)
# ---------------------------------------------------------------------------

# TODO: Task 18.3 — add tests for api.validate()


# ---------------------------------------------------------------------------
# validate() tests  (Task 18.3)
# ---------------------------------------------------------------------------

import csv as _csv
import io as _io


def _write_csv(path: Path, rows: list[dict]) -> None:
    """Write a list of dicts to a CSV file."""
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    buf = _io.StringIO()
    writer = _csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    path.write_text(buf.getvalue(), encoding="utf-8")


def _write_policy(path: Path, policy_dict: dict) -> None:
    """Write a policy dict to a JSON file."""
    path.write_text(json.dumps(policy_dict), encoding="utf-8")


def test_validate_clean_dataset_passes(tmp_path: Path) -> None:
    """All records satisfy all rules -> passed=True, no findings."""
    csv_file = tmp_path / "data.csv"
    _write_csv(csv_file, [{"id": "1", "name": "Alice"}, {"id": "2", "name": "Bob"}])
    policy_file = tmp_path / "policy.json"
    _write_policy(
        policy_file,
        {
            "name": "p",
            "rules": [
                {
                    "name": "id_req",
                    "field": "id",
                    "type": "required",
                    "severity": "error",
                }
            ],
        },
    )

    from policy_dq.api import validate

    report = validate(csv_file, policy_file)

    assert report.passed is True
    assert report.findings == []
    assert report.total_records == 2
    assert report.policy_name == "p"


def test_validate_missing_required_field_produces_finding(tmp_path: Path) -> None:
    """Record with empty required field -> one Finding with correct details."""
    csv_file = tmp_path / "data.csv"
    _write_csv(csv_file, [{"id": "", "name": "Alice"}])
    policy_file = tmp_path / "policy.json"
    _write_policy(
        policy_file,
        {
            "name": "p",
            "rules": [
                {
                    "name": "id_req",
                    "field": "id",
                    "type": "required",
                    "severity": "error",
                }
            ],
        },
    )

    from policy_dq.api import validate

    report = validate(csv_file, policy_file)

    assert report.passed is False
    assert len(report.findings) == 1
    assert report.findings[0].rule_name == "id_req"
    assert report.findings[0].field == "id"
    assert report.findings[0].record_index == 0


def test_validate_uniqueness_across_records(tmp_path: Path) -> None:
    """Duplicate values in a field -> uniqueness findings."""
    csv_file = tmp_path / "data.csv"
    _write_csv(csv_file, [{"id": "1"}, {"id": "1"}, {"id": "2"}])
    policy_file = tmp_path / "policy.json"
    _write_policy(
        policy_file,
        {
            "name": "p",
            "rules": [
                {
                    "name": "id_unique",
                    "field": "id",
                    "type": "unique",
                    "severity": "error",
                }
            ],
        },
    )

    from policy_dq.api import validate

    report = validate(csv_file, policy_file)

    assert report.passed is False
    assert len(report.findings) == 1  # second occurrence of "1"
    assert report.findings[0].rule_name == "id_unique"


def test_validate_writes_reports_to_output_dir(tmp_path: Path) -> None:
    """With output_dir set, JSON and Markdown reports are written."""
    csv_file = tmp_path / "data.csv"
    _write_csv(csv_file, [{"id": "1"}])
    policy_file = tmp_path / "policy.json"
    _write_policy(
        policy_file,
        {
            "name": "p",
            "rules": [
                {
                    "name": "id_req",
                    "field": "id",
                    "type": "required",
                    "severity": "error",
                }
            ],
        },
    )
    out_dir = tmp_path / "reports"

    from policy_dq.api import validate

    validate(csv_file, policy_file, output_dir=out_dir)

    assert (out_dir / "data_report.json").exists()
    assert (out_dir / "data_report.md").exists()


def test_validate_no_output_dir_writes_no_files(tmp_path: Path) -> None:
    """Without output_dir, no report files are written."""
    csv_file = tmp_path / "data.csv"
    _write_csv(csv_file, [{"id": "1"}])
    policy_file = tmp_path / "policy.json"
    _write_policy(
        policy_file,
        {
            "name": "p",
            "rules": [
                {
                    "name": "id_req",
                    "field": "id",
                    "type": "required",
                    "severity": "error",
                }
            ],
        },
    )

    from policy_dq.api import validate

    validate(csv_file, policy_file)

    assert not list(tmp_path.glob("*_report.json"))
    assert not list(tmp_path.glob("*_report.md"))


def test_validate_empty_dataset(tmp_path: Path) -> None:
    """Empty dataset (header only) -> passed=True, total_records=0, no findings."""
    csv_file = tmp_path / "empty.csv"
    csv_file.write_text("id,name\n", encoding="utf-8")
    policy_file = tmp_path / "policy.json"
    _write_policy(
        policy_file,
        {
            "name": "p",
            "rules": [
                {
                    "name": "id_req",
                    "field": "id",
                    "type": "required",
                    "severity": "error",
                }
            ],
        },
    )

    from policy_dq.api import validate

    report = validate(csv_file, policy_file)

    assert report.passed is True
    assert report.total_records == 0
    assert report.findings == []


def test_validate_finding_counts_correct(tmp_path: Path) -> None:
    """finding_counts reflects actual severity distribution."""
    csv_file = tmp_path / "data.csv"
    _write_csv(csv_file, [{"id": "", "age": "abc"}, {"id": "1", "age": "25"}])
    policy_file = tmp_path / "policy.json"
    _write_policy(
        policy_file,
        {
            "name": "p",
            "rules": [
                {
                    "name": "id_req",
                    "field": "id",
                    "type": "required",
                    "severity": "error",
                },
                {
                    "name": "age_range",
                    "field": "age",
                    "type": "range",
                    "params": {"min": 0, "max": 150},
                    "severity": "warning",
                },
            ],
        },
    )

    from policy_dq.api import validate

    report = validate(csv_file, policy_file)

    assert report.finding_counts["error"] == 1  # id missing on record 0
    assert report.finding_counts["warning"] == 1  # age "abc" not numeric on record 0


def test_validate_deterministic_findings_order(tmp_path: Path) -> None:
    """Same inputs always produce identical finding lists."""
    csv_file = tmp_path / "data.csv"
    _write_csv(csv_file, [{"id": "", "name": ""}, {"id": "", "name": "Bob"}])
    policy_file = tmp_path / "policy.json"
    _write_policy(
        policy_file,
        {
            "name": "p",
            "rules": [
                {
                    "name": "id_req",
                    "field": "id",
                    "type": "required",
                    "severity": "error",
                },
                {
                    "name": "name_req",
                    "field": "name",
                    "type": "required",
                    "severity": "warning",
                },
            ],
        },
    )

    from policy_dq.api import validate

    report1 = validate(csv_file, policy_file)
    report2 = validate(csv_file, policy_file)

    assert len(report1.findings) == len(report2.findings)
    for f1, f2 in zip(report1.findings, report2.findings):
        assert f1.rule_name == f2.rule_name
        assert f1.record_index == f2.record_index
        assert f1.severity == f2.severity


def test_validate_missing_dataset_raises(tmp_path: Path) -> None:
    """Missing dataset file -> FileNotFoundError."""
    policy_file = tmp_path / "policy.json"
    _write_policy(policy_file, {"name": "p", "rules": []})

    from policy_dq.api import validate

    with pytest.raises(FileNotFoundError):
        validate(tmp_path / "nonexistent.csv", policy_file)


def test_validate_missing_rules_raises(tmp_path: Path) -> None:
    """Missing rules file -> FileNotFoundError."""
    csv_file = tmp_path / "data.csv"
    _write_csv(csv_file, [{"id": "1"}])

    from policy_dq.api import validate

    with pytest.raises(FileNotFoundError):
        validate(csv_file, tmp_path / "nonexistent.json")


def test_validate_multiple_rule_types(tmp_path: Path) -> None:
    """Record-level and dataset-level rules both run and produce findings."""
    csv_file = tmp_path / "data.csv"
    _write_csv(
        csv_file,
        [
            {"id": "1", "age": "200"},  # age out of range
            {"id": "1", "age": "25"},  # duplicate id
        ],
    )
    policy_file = tmp_path / "policy.json"
    _write_policy(
        policy_file,
        {
            "name": "p",
            "rules": [
                {
                    "name": "age_range",
                    "field": "age",
                    "type": "range",
                    "params": {"min": 0, "max": 150},
                    "severity": "warning",
                },
                {
                    "name": "id_unique",
                    "field": "id",
                    "type": "unique",
                    "severity": "error",
                },
            ],
        },
    )

    from policy_dq.api import validate

    report = validate(csv_file, policy_file)

    rule_names = {f.rule_name for f in report.findings}
    assert "age_range" in rule_names  # record-level finding
    assert "id_unique" in rule_names  # dataset-level finding
