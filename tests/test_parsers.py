"""Tests for parsers.py — parse_csv (Task 3.1)."""

from __future__ import annotations

import csv
import io
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from policy_dq.parsers import parse_csv

# ---------------------------------------------------------------------------
# Example-based tests
# ---------------------------------------------------------------------------


def test_normal_csv(tmp_path: Path) -> None:
    """Normal CSV with 3 rows and 3 columns returns a list of 3 Records."""
    csv_file = tmp_path / "data.csv"
    csv_file.write_text(
        "name,age,city\nAlice,30,NY\nBob,25,LA\nCarol,28,SF\n", encoding="utf-8"
    )

    result = parse_csv(csv_file)

    assert len(result) == 3
    assert result[0] == {"name": "Alice", "age": "30", "city": "NY"}
    assert result[1] == {"name": "Bob", "age": "25", "city": "LA"}
    assert result[2] == {"name": "Carol", "age": "28", "city": "SF"}


def test_bom_stripping(tmp_path: Path) -> None:
    """CSV file with UTF-8 BOM: first column header must not contain the BOM character."""
    csv_file = tmp_path / "bom.csv"
    # Write with explicit BOM prefix
    csv_file.write_bytes("\ufeff".encode("utf-8") + b"id,value\n1,alpha\n2,beta\n")

    result = parse_csv(csv_file)

    assert len(result) == 2
    # None of the keys in any record should contain the BOM character
    for record in result:
        for key in record:
            assert "\ufeff" not in key, f"BOM found in key: {key!r}"
    assert result[0]["id"] == "1"
    assert result[0]["value"] == "alpha"


def test_header_only_file(tmp_path: Path) -> None:
    """CSV file with only a header row returns an empty list."""
    csv_file = tmp_path / "header_only.csv"
    csv_file.write_text("name,age,city\n", encoding="utf-8")

    result = parse_csv(csv_file)

    assert result == []


def test_completely_empty_file(tmp_path: Path) -> None:
    """Completely empty CSV file returns an empty list."""
    csv_file = tmp_path / "empty.csv"
    csv_file.write_text("", encoding="utf-8")

    result = parse_csv(csv_file)

    assert result == []


def test_missing_file_raises_file_not_found_error(tmp_path: Path) -> None:
    """Absent file path raises FileNotFoundError with the path in the message."""
    missing = tmp_path / "no_such_file.csv"

    with pytest.raises(FileNotFoundError) as exc_info:
        parse_csv(missing)

    assert str(missing) in str(exc_info.value)


def test_valid_file_does_not_raise(tmp_path: Path) -> None:
    """A well-formed CSV does not raise any exception."""
    csv_file = tmp_path / "valid.csv"
    csv_file.write_text("x,y\n1,2\n", encoding="utf-8")

    # Should not raise
    result = parse_csv(csv_file)
    assert isinstance(result, list)


# ---------------------------------------------------------------------------
# Property-based test
# ---------------------------------------------------------------------------


# Feature: policy-dq, Property 1: CSV parsing preserves structure
@given(
    headers=st.lists(
        st.text(
            min_size=1,
            max_size=12,
            alphabet=st.characters(
                whitelist_categories=("Lu", "Ll", "Nd"),
                whitelist_characters="_",
            ),
        ),
        min_size=1,
        max_size=6,
        unique=True,
    ),
    num_rows=st.integers(min_value=0, max_value=10),
)
@settings(max_examples=200)
def test_csv_parsing_preserves_structure(headers: list[str], num_rows: int) -> None:
    # Feature: policy-dq, Property 1: CSV parsing preserves structure
    rows = [
        dict(zip(headers, [str(i * j) for j in range(len(headers))]))
        for i in range(num_rows)
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=headers)
    writer.writeheader()
    writer.writerows(rows)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".csv", encoding="utf-8", delete=False
    ) as fh:
        fh.write(buf.getvalue())
        csv_path = Path(fh.name)

    try:
        result = parse_csv(csv_path)
    finally:
        csv_path.unlink(missing_ok=True)

    assert len(result) == num_rows
    for record in result:
        assert set(record.keys()) == set(headers)


# ---------------------------------------------------------------------------
# parse_json — example-based tests (Task 3.2)
# ---------------------------------------------------------------------------

import json as _json
import os

from policy_dq.parsers import parse_json


def test_json_array_of_objects(tmp_path: Path) -> None:
    """Array of objects returns a list of Records with correct values."""
    json_file = tmp_path / "data.json"
    json_file.write_text('[{"a": 1}, {"a": 2}]', encoding="utf-8")

    result = parse_json(json_file)

    assert len(result) == 2
    assert result[0] == {"a": 1}
    assert result[1] == {"a": 2}


def test_json_single_object(tmp_path: Path) -> None:
    """Single top-level object is wrapped in a list of one Record."""
    json_file = tmp_path / "single.json"
    json_file.write_text('{"x": "hello", "y": 42}', encoding="utf-8")

    result = parse_json(json_file)

    assert len(result) == 1
    assert result[0] == {"x": "hello", "y": 42}


def test_json_missing_file_raises(tmp_path: Path) -> None:
    """Absent JSON file raises FileNotFoundError with the path in the message."""
    missing = tmp_path / "no_such_file.json"

    with pytest.raises(FileNotFoundError) as exc_info:
        parse_json(missing)

    assert str(missing) in str(exc_info.value)


def test_json_invalid_syntax_raises(tmp_path: Path) -> None:
    """Invalid JSON syntax raises ValueError."""
    bad_file = tmp_path / "bad.json"
    bad_file.write_text("{bad json}", encoding="utf-8")

    with pytest.raises(ValueError):
        parse_json(bad_file)


def test_json_array_of_non_objects_raises(tmp_path: Path) -> None:
    """Array containing non-object elements raises ValueError with index info."""
    json_file = tmp_path / "nums.json"
    json_file.write_text("[1, 2, 3]", encoding="utf-8")

    with pytest.raises(ValueError) as exc_info:
        parse_json(json_file)

    assert "index 0" in str(exc_info.value)


def test_json_top_level_scalar_raises(tmp_path: Path) -> None:
    """Top-level scalar raises ValueError."""
    json_file = tmp_path / "scalar.json"
    json_file.write_text('"just a string"', encoding="utf-8")

    with pytest.raises(ValueError):
        parse_json(json_file)


def test_json_empty_array(tmp_path: Path) -> None:
    """Empty JSON array returns an empty list without raising."""
    json_file = tmp_path / "empty.json"
    json_file.write_text("[]", encoding="utf-8")

    result = parse_json(json_file)

    assert result == []


# ---------------------------------------------------------------------------
# parse_json — property-based tests (Task 3.2)
# ---------------------------------------------------------------------------


# Feature: policy-dq, Property 2: JSON array round-trip preserves content
@given(
    records=st.lists(
        st.dictionaries(
            st.text(
                min_size=1,
                max_size=10,
                alphabet=st.characters(
                    whitelist_categories=("Lu", "Ll", "Nd"),
                    whitelist_characters="_",
                ),
            ),
            st.one_of(st.text(max_size=20), st.integers(), st.none()),
            min_size=1,
            max_size=5,
        ),
        min_size=0,
        max_size=10,
    )
)
@settings(max_examples=200)
def test_json_array_round_trip(records: list[dict]) -> None:
    # Feature: policy-dq, Property 2: JSON array round-trip preserves content
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        _json.dump(records, f)
        fname = f.name
    try:
        result = parse_json(fname)
        assert result == records
    finally:
        os.unlink(fname)


# Feature: policy-dq, Property 3: JSON single-object wrapping
@given(
    record=st.dictionaries(
        st.text(
            min_size=1,
            max_size=10,
            alphabet=st.characters(
                whitelist_categories=("Lu", "Ll", "Nd"),
                whitelist_characters="_",
            ),
        ),
        st.one_of(st.text(max_size=20), st.integers(), st.none()),
        min_size=1,
        max_size=5,
    )
)
@settings(max_examples=200)
def test_json_single_object_wrapping(record: dict) -> None:
    # Feature: policy-dq, Property 3: JSON single-object wrapping
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        _json.dump(record, f)
        fname = f.name
    try:
        result = parse_json(fname)
        assert len(result) == 1
        assert result[0] == record
    finally:
        os.unlink(fname)
