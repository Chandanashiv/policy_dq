"""Shared pytest fixtures for the policy_dq test suite.

Fixtures defined here are available to all tests without import.
Sub-package conftest files in validators/ and reporters/ may add
further specialised fixtures.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest

from policy_dq.models import Policy, Rule, Severity

# ---------------------------------------------------------------------------
# tmp_dir  — explicit alias for pytest's built-in tmp_path
# ---------------------------------------------------------------------------


@pytest.fixture()
def tmp_dir(tmp_path: Path) -> Path:
    """Return a temporary directory Path (alias for tmp_path)."""
    return tmp_path


# ---------------------------------------------------------------------------
# sample_policy  — a minimal valid Policy object
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_policy() -> Policy:
    """Return a minimal valid Policy with two rules (required + range)."""
    return Policy(
        name="sample-policy",
        rules=[
            Rule(
                name="id_required",
                field="id",
                type="required",
                severity=Severity.error,
            ),
            Rule(
                name="age_range",
                field="age",
                type="range",
                params={"min": 0, "max": 150},
                severity=Severity.warning,
            ),
        ],
    )


# ---------------------------------------------------------------------------
# sample_records  — a small list of Record dicts
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_records() -> list[dict]:
    """Return a small list of valid Records matching sample_policy fields."""
    return [
        {"id": "1", "age": "25"},
        {"id": "2", "age": "42"},
        {"id": "3", "age": "67"},
    ]


# ---------------------------------------------------------------------------
# sample_csv_file  — writes sample_records to a CSV file and returns its Path
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_csv_file(tmp_path: Path, sample_records: list[dict]) -> Path:
    """Write sample_records to a CSV file and return its Path."""
    path = tmp_path / "sample_data.csv"
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(sample_records[0].keys()))
    writer.writeheader()
    writer.writerows(sample_records)
    path.write_text(buf.getvalue(), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# sample_json_file  — writes sample_records to a JSON file and returns its Path
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_json_file(tmp_path: Path, sample_records: list[dict]) -> Path:
    """Write sample_records to a JSON file (array of objects) and return its Path."""
    path = tmp_path / "sample_data.json"
    path.write_text(json.dumps(sample_records), encoding="utf-8")
    return path
