"""Tests for validators/type_check.py — unit and property-based tests."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from policy_dq.models import Rule, Severity
from policy_dq.validators.type_check import validate

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_rule(type_name: str, format_: str | None = None, field: str = "value") -> Rule:
    params: dict = {"type": type_name}
    if format_ is not None:
        params["format"] = format_
    return Rule(
        name="r",
        field=field,
        type="type_check",
        params=params,
        severity=Severity.warning,
    )


# ---------------------------------------------------------------------------
# Unit tests — integer
# ---------------------------------------------------------------------------


def test_integer_valid():
    rule = make_rule("integer")
    assert validate({"value": "42"}, 0, rule) == []


def test_integer_float_string_is_invalid():
    rule = make_rule("integer")
    findings = validate({"value": "3.14"}, 0, rule)
    assert len(findings) == 1
    assert "integer" in findings[0].message


def test_integer_alpha_string_is_invalid():
    rule = make_rule("integer")
    findings = validate({"value": "abc"}, 0, rule)
    assert len(findings) == 1


def test_integer_negative_valid():
    rule = make_rule("integer")
    assert validate({"value": "-7"}, 0, rule) == []


# ---------------------------------------------------------------------------
# Unit tests — float
# ---------------------------------------------------------------------------


def test_float_valid():
    rule = make_rule("float")
    assert validate({"value": "3.14"}, 0, rule) == []


def test_float_multiple_dots_invalid():
    rule = make_rule("float")
    findings = validate({"value": "3.14.1"}, 0, rule)
    assert len(findings) == 1


def test_float_alpha_string_invalid():
    rule = make_rule("float")
    findings = validate({"value": "abc"}, 0, rule)
    assert len(findings) == 1


def test_float_integer_string_valid():
    # An integer string is a valid float
    rule = make_rule("float")
    assert validate({"value": "10"}, 0, rule) == []


# ---------------------------------------------------------------------------
# Unit tests — date
# ---------------------------------------------------------------------------


def test_date_valid_default_format():
    rule = make_rule("date", format_="%Y-%m-%d")
    assert validate({"value": "2024-01-15"}, 0, rule) == []


def test_date_wrong_order_invalid():
    rule = make_rule("date", format_="%Y-%m-%d")
    findings = validate({"value": "15-01-2024"}, 0, rule)
    assert len(findings) == 1


def test_date_non_date_string_invalid():
    rule = make_rule("date", format_="%Y-%m-%d")
    findings = validate({"value": "not-a-date"}, 0, rule)
    assert len(findings) == 1


def test_date_custom_format_valid():
    rule = make_rule("date", format_="%d/%m/%Y")
    assert validate({"value": "15/01/2024"}, 0, rule) == []


# ---------------------------------------------------------------------------
# Unit tests — boolean
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "val",
    [
        "true",
        "True",
        "TRUE",
        "1",
        "yes",
        "YES",
        "false",
        "False",
        "FALSE",
        "0",
        "no",
        "No",
    ],
)
def test_boolean_valid_values(val):
    rule = make_rule("boolean")
    assert validate({"value": val}, 0, rule) == []


@pytest.mark.parametrize("val", ["maybe", "2", "yep", "nope", "y", "n"])
def test_boolean_invalid_values(val):
    rule = make_rule("boolean")
    findings = validate({"value": val}, 0, rule)
    assert len(findings) == 1


# ---------------------------------------------------------------------------
# Unit tests — edge cases
# ---------------------------------------------------------------------------


def test_field_absent_returns_empty():
    rule = make_rule("integer")
    assert validate({"other_field": "42"}, 0, rule) == []


def test_field_value_none_returns_empty():
    rule = make_rule("integer")
    assert validate({"value": None}, 0, rule) == []


def test_no_type_in_params_returns_empty():
    rule = Rule(
        name="r", field="value", type="type_check", params={}, severity=Severity.warning
    )
    assert validate({"value": "abc"}, 0, rule) == []


def test_finding_fields_populated():
    rule = Rule(
        name="age_type",
        field="age",
        type="type_check",
        params={"type": "integer"},
        severity=Severity.error,
    )
    findings = validate({"age": "not_an_int"}, 5, rule)
    assert len(findings) == 1
    f = findings[0]
    assert f.rule_name == "age_type"
    assert f.field == "age"
    assert f.record_index == 5
    assert f.severity == Severity.error


# ---------------------------------------------------------------------------
# Property-based tests
# **Validates: Requirements 10**
# ---------------------------------------------------------------------------


@given(
    field=st.text(
        min_size=1,
        max_size=15,
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"),
            whitelist_characters="_",
        ),
    ),
    record_index=st.integers(min_value=0, max_value=100),
    int_value=st.integers(),
)
@settings(max_examples=200)
def test_type_check_integer_valid(field, record_index, int_value):
    """Property 10: integer values parse without Finding."""
    rule = Rule(
        name="r",
        field=field,
        type="type_check",
        params={"type": "integer"},
        severity=Severity.warning,
    )
    record = {field: str(int_value)}
    findings = validate(record, record_index, rule)
    assert len(findings) == 0


@given(
    field=st.text(
        min_size=1,
        max_size=15,
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"),
            whitelist_characters="_",
        ),
    ),
    record_index=st.integers(min_value=0, max_value=100),
    float_value=st.floats(allow_nan=False, allow_infinity=False),
)
@settings(max_examples=200)
def test_type_check_float_valid(field, record_index, float_value):
    """Property 10: float values parse without Finding."""
    rule = Rule(
        name="r",
        field=field,
        type="type_check",
        params={"type": "float"},
        severity=Severity.warning,
    )
    record = {field: str(float_value)}
    findings = validate(record, record_index, rule)
    assert len(findings) == 0
