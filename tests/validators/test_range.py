"""Tests for the range_check validator."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from policy_dq.models import Rule, Severity
from policy_dq.validators.range_check import validate

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rule(min_val=None, max_val=None, severity=Severity.warning):
    params = {}
    if min_val is not None:
        params["min"] = min_val
    if max_val is not None:
        params["max"] = max_val
    return Rule(
        name="range_rule", field="score", type="range", params=params, severity=severity
    )


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


def test_value_within_range_returns_empty():
    findings = validate({"score": "5"}, 0, _rule(min_val=0, max_val=10))
    assert findings == []


def test_value_equals_min_inclusive():
    findings = validate({"score": "0"}, 0, _rule(min_val=0, max_val=10))
    assert findings == []


def test_value_equals_max_inclusive():
    findings = validate({"score": "10"}, 0, _rule(min_val=0, max_val=10))
    assert findings == []


def test_value_below_min_returns_finding():
    findings = validate({"score": "-1"}, 0, _rule(min_val=0, max_val=10))
    assert len(findings) == 1
    assert "below minimum" in findings[0].message


def test_value_above_max_returns_finding():
    findings = validate({"score": "11"}, 0, _rule(min_val=0, max_val=10))
    assert len(findings) == 1
    assert "exceeds maximum" in findings[0].message


def test_only_min_value_above_min():
    findings = validate({"score": "5"}, 0, _rule(min_val=0))
    assert findings == []


def test_only_max_value_below_max():
    findings = validate({"score": "5"}, 0, _rule(max_val=10))
    assert findings == []


def test_no_bounds_returns_empty():
    findings = validate({"score": "999"}, 0, _rule())
    assert findings == []


def test_non_numeric_value_returns_finding():
    findings = validate({"score": "abc"}, 0, _rule(min_val=0, max_val=10))
    assert len(findings) == 1
    assert "cannot be parsed" in findings[0].message


def test_absent_field_returns_empty():
    findings = validate({"other": "5"}, 0, _rule(min_val=0, max_val=10))
    assert findings == []


def test_none_value_returns_empty():
    findings = validate({"score": None}, 0, _rule(min_val=0, max_val=10))
    assert findings == []


def test_integer_value_works():
    findings = validate({"score": 5}, 0, _rule(min_val=0, max_val=10))
    assert findings == []


def test_finding_severity_matches_rule():
    findings = validate(
        {"score": "-1"}, 0, _rule(min_val=0, max_val=10, severity=Severity.error)
    )
    assert len(findings) == 1
    assert findings[0].severity == Severity.error


# ---------------------------------------------------------------------------
# Property-based test
# ---------------------------------------------------------------------------


@given(
    field=st.just("score"),
    record_index=st.integers(min_value=0, max_value=100),
    min_val=st.floats(
        min_value=-1000, max_value=0, allow_nan=False, allow_infinity=False
    ),
    max_val=st.floats(
        min_value=0, max_value=1000, allow_nan=False, allow_infinity=False
    ),
    value=st.floats(
        min_value=-2000, max_value=2000, allow_nan=False, allow_infinity=False
    ),
)
@settings(max_examples=200)
def test_range_correctness(field, record_index, min_val, max_val, value):
    """**Validates: Requirements 8.1, 8.2, 8.3, 8.4**

    Feature: policy-dq, Property 12: Range validator correctness
    """
    rule = Rule(
        name="r",
        field=field,
        type="range",
        params={"min": min_val, "max": max_val},
        severity=Severity.warning,
    )
    record = {field: str(value)}
    findings = validate(record, record_index, rule)
    if min_val <= value <= max_val:
        assert len(findings) == 0
    else:
        assert len(findings) == 1
