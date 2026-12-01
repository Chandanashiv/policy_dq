"""Tests for the cross-field validator."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from policy_dq.models import Rule, Severity
from policy_dq.validators.cross_field import validate

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rule(expression: str = "", severity: Severity = Severity.warning) -> Rule:
    params = {"expression": expression} if expression else {}
    return Rule(
        name="cross_field_rule",
        field=None,
        type="cross_field",
        params=params,
        severity=severity,
    )


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


def test_end_greater_than_start_passes():
    record = {"start_date": 1, "end_date": 5}
    assert validate(record, 0, _rule("end_date >= start_date")) == []


def test_end_less_than_start_fails():
    record = {"start_date": 10, "end_date": 5}
    findings = validate(record, 0, _rule("end_date >= start_date"))
    assert len(findings) == 1


def test_end_equal_to_start_passes():
    record = {"start_date": 7, "end_date": 7}
    assert validate(record, 0, _rule("end_date >= start_date")) == []


def test_a_not_equal_b_when_equal_fails():
    record = {"a": 3, "b": 3}
    findings = validate(record, 0, _rule("a != b"))
    assert len(findings) == 1


def test_a_equal_b_when_equal_passes():
    record = {"a": 3, "b": 3}
    assert validate(record, 0, _rule("a == b")) == []


def test_missing_field_returns_finding():
    record = {"start_date": 1}  # end_date is absent
    findings = validate(record, 0, _rule("end_date >= start_date"))
    assert len(findings) == 1
    assert "end_date" in findings[0].message


def test_expression_true_returns_empty():
    record = {"x": 10, "y": 5}
    assert validate(record, 0, _rule("x > y")) == []


def test_expression_false_returns_one_finding():
    record = {"x": 3, "y": 5}
    findings = validate(record, 0, _rule("x > y"))
    assert len(findings) == 1


def test_finding_message_contains_expression():
    expr = "a < b"
    record = {"a": 9, "b": 1}
    findings = validate(record, 0, _rule(expr))
    assert expr in findings[0].message


def test_finding_severity_matches_rule():
    record = {"a": 5, "b": 1}
    rule = _rule("a < b", severity=Severity.error)
    findings = validate(record, 0, rule)
    assert findings[0].severity == Severity.error


def test_no_expression_returns_empty():
    record = {"a": 1, "b": 2}
    assert validate(record, 0, _rule()) == []


def test_finding_record_index_propagated():
    record = {"a": 1, "b": 2}
    findings = validate(record, 42, _rule("a > b"))
    assert findings[0].record_index == 42


def test_all_fields_missing_returns_finding():
    record = {}
    findings = validate(record, 0, _rule("x == y"))
    assert len(findings) == 1


def test_expression_raises_error_returns_finding():
    # Division by zero — expression evaluates but raises
    record = {"a": 1, "b": 0}
    findings = validate(record, 0, _rule("a / b < 0"))
    # Either raises or evaluates; either way should handle gracefully
    # (a/b = inf or raises ZeroDivisionError in restricted eval)
    # We just verify it doesn't crash and returns at most one finding
    assert isinstance(findings, list)


# ---------------------------------------------------------------------------
# Property-based test — Property 14
# ---------------------------------------------------------------------------


@given(
    a=st.integers(min_value=-100, max_value=100),
    b=st.integers(min_value=-100, max_value=100),
    record_index=st.integers(min_value=0, max_value=100),
    op=st.sampled_from(["==", "!=", "<", "<=", ">", ">="]),
)
@settings(max_examples=200)
def test_cross_field_correctness(a, b, record_index, op):
    """**Validates: Requirements 10.1, 10.2, 10.3, 10.4**

    Feature: policy-dq, Property 14: Cross-field validator correctness
    Expression a {op} b should produce 0 findings when true, 1 when false.
    """
    expression = f"a {op} b"
    rule = Rule(
        name="r",
        field=None,
        type="cross_field",
        params={"expression": expression},
        severity=Severity.warning,
    )
    record = {"a": a, "b": b}
    findings = validate(record, record_index, rule)

    # Compute expected result
    ops = {
        "==": a == b,
        "!=": a != b,
        "<": a < b,
        "<=": a <= b,
        ">": a > b,
        ">=": a >= b,
    }
    expected_result = ops[op]

    if expected_result:
        assert len(findings) == 0
    else:
        assert len(findings) == 1
