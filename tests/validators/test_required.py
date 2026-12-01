"""Tests for the required field validator."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from policy_dq.models import Rule, Severity
from policy_dq.validators.required import validate

# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


def make_rule(
    field: str | None = "name", severity: Severity = Severity.warning
) -> Rule:
    return Rule(name="required_rule", field=field, type="required", severity=severity)


def test_field_absent_produces_one_finding():
    rule = make_rule(field="name")
    record: dict = {}
    findings = validate(record, 0, rule)
    assert len(findings) == 1
    assert findings[0].rule_name == "required_rule"
    assert findings[0].field == "name"
    assert findings[0].record_index == 0
    assert findings[0].severity == Severity.warning


def test_field_empty_string_produces_one_finding():
    rule = make_rule(field="name")
    record = {"name": ""}
    findings = validate(record, 5, rule)
    assert len(findings) == 1
    assert findings[0].field == "name"
    assert findings[0].record_index == 5


def test_field_none_produces_one_finding():
    rule = make_rule(field="name")
    record = {"name": None}
    findings = validate(record, 3, rule)
    assert len(findings) == 1
    assert findings[0].field == "name"
    assert findings[0].record_index == 3


def test_field_non_empty_string_produces_no_finding():
    rule = make_rule(field="name")
    record = {"name": "Alice"}
    findings = validate(record, 0, rule)
    assert findings == []


def test_field_string_zero_produces_no_finding():
    """The string '0' is non-empty and should not trigger a finding."""
    rule = make_rule(field="count")
    record = {"count": "0"}
    findings = validate(record, 0, rule)
    assert findings == []


def test_field_integer_zero_produces_no_finding():
    """The integer 0 is non-None and non-empty-string; should not trigger a finding."""
    rule = make_rule(field="count")
    record = {"count": 0}
    findings = validate(record, 0, rule)
    assert findings == []


def test_rule_field_none_produces_no_finding():
    """When the rule has no field set, validate should return an empty list."""
    rule = make_rule(field=None)
    record = {"name": "Alice"}
    findings = validate(record, 0, rule)
    assert findings == []


def test_severity_warning_propagates():
    rule = make_rule(field="name", severity=Severity.warning)
    record: dict = {}
    findings = validate(record, 0, rule)
    assert len(findings) == 1
    assert findings[0].severity == Severity.warning


def test_severity_error_propagates():
    rule = make_rule(field="name", severity=Severity.error)
    record: dict = {}
    findings = validate(record, 0, rule)
    assert len(findings) == 1
    assert findings[0].severity == Severity.error


# ---------------------------------------------------------------------------
# Property-based tests
# ---------------------------------------------------------------------------


# Feature: policy-dq, Property 8: Required validator — missing or empty triggers Finding
@given(
    field=st.text(min_size=1, max_size=20),
    record_index=st.integers(min_value=0, max_value=1000),
    missing_or_empty=st.one_of(st.none(), st.just("")),
)
@settings(max_examples=200)
def test_required_missing_or_empty_triggers_finding(
    field, record_index, missing_or_empty
):
    """**Validates: Requirements 5.1, 5.2**"""
    # Feature: policy-dq, Property 8: Required validator — missing or empty triggers Finding
    rule = Rule(name="r", field=field, type="required", severity=Severity.warning)
    if missing_or_empty is None:
        # Field present with None value
        record = {field: None}
    else:
        # Field present with empty string
        record = {field: ""}
    findings = validate(record, record_index, rule)
    assert len(findings) == 1
    assert findings[0].field == field
    assert findings[0].record_index == record_index


# Also test absent field
@given(
    field=st.text(min_size=1, max_size=20),
    record_index=st.integers(min_value=0, max_value=1000),
    other_key=st.text(min_size=1, max_size=20).filter(lambda k: True),
)
@settings(max_examples=200)
def test_required_absent_field_triggers_finding(field, record_index, other_key):
    """**Validates: Requirements 5.1** — absent field triggers Finding"""
    # Feature: policy-dq, Property 8 (absent): absent field triggers Finding
    rule = Rule(name="r", field=field, type="required", severity=Severity.error)
    record: dict = {}  # field is absent
    findings = validate(record, record_index, rule)
    assert len(findings) == 1


# Feature: policy-dq, Property 9: Required validator — non-empty produces no Finding
@given(
    field=st.text(min_size=1, max_size=20),
    value=st.one_of(
        st.text(min_size=1, max_size=50),  # non-empty strings
        st.integers(),  # integers
        st.floats(allow_nan=False),  # floats
        st.booleans(),  # bools
    ),
    record_index=st.integers(min_value=0, max_value=1000),
)
@settings(max_examples=200)
def test_required_non_empty_produces_no_finding(field, value, record_index):
    """**Validates: Requirements 5.3**"""
    # Feature: policy-dq, Property 9: Required validator — non-empty produces no Finding
    rule = Rule(name="r", field=field, type="required", severity=Severity.warning)
    record = {field: value}
    findings = validate(record, record_index, rule)
    assert len(findings) == 0
