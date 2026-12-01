"""Tests for validators/regex_check.py."""

from __future__ import annotations

import re

from hypothesis import given, settings
from hypothesis import strategies as st

from policy_dq.models import Finding, Rule, Severity
from policy_dq.validators.regex_check import validate

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rule(
    pattern: str = r"\d+", field: str = "code", severity: Severity = Severity.warning
) -> Rule:
    return Rule(
        name="regex_rule",
        field=field,
        type="regex",
        params={"pattern": pattern},
        severity=severity,
    )


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


def test_match_returns_empty_list():
    """Value that fully matches the pattern → no findings."""
    rule = _rule(pattern=r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
    record = {"code": "user@example.com"}
    assert validate(record, 0, rule) == []


def test_no_match_returns_one_finding():
    """Value that does not match → exactly one Finding."""
    rule = _rule(pattern=r"\d+")
    record = {"code": "abc"}
    findings = validate(record, 0, rule)
    assert len(findings) == 1
    assert isinstance(findings[0], Finding)


def test_field_absent_returns_empty_list():
    """Record missing the field → no findings."""
    rule = _rule(field="missing_field")
    record = {"other": "value"}
    assert validate(record, 0, rule) == []


def test_field_value_none_returns_empty_list():
    """Field present but value is None → no findings."""
    rule = _rule()
    record = {"code": None}
    assert validate(record, 0, rule) == []


def test_no_pattern_returns_empty_list():
    """params has no 'pattern' key → no findings."""
    rule = Rule(
        name="r", field="code", type="regex", params={}, severity=Severity.warning
    )
    record = {"code": "anything"}
    assert validate(record, 0, rule) == []


def test_finding_message_contains_value_and_pattern():
    """Finding message includes both the value and the pattern."""
    pattern = r"\d+"
    value = "abc"
    rule = _rule(pattern=pattern)
    record = {"code": value}
    findings = validate(record, 0, rule)
    assert len(findings) == 1
    assert value in findings[0].message
    assert pattern in findings[0].message


def test_finding_severity_matches_rule_severity():
    """Finding severity matches the rule's configured severity."""
    rule = _rule(severity=Severity.error)
    record = {"code": "not-digits"}
    findings = validate(record, 0, rule)
    assert len(findings) == 1
    assert findings[0].severity == Severity.error


def test_digit_pattern_matches_digits():
    """Pattern \\d+ matches '123' but not 'abc'."""
    rule = _rule(pattern=r"\d+")
    assert validate({"code": "123"}, 0, rule) == []
    assert len(validate({"code": "abc"}, 0, rule)) == 1


def test_fullmatch_required_partial_does_not_pass():
    """\\d+ on '123abc' must produce a finding — partial match is not enough."""
    rule = _rule(pattern=r"\d+")
    record = {"code": "123abc"}
    findings = validate(record, 0, rule)
    assert len(findings) == 1


# ---------------------------------------------------------------------------
# Property-based test
# ---------------------------------------------------------------------------


# **Validates: Requirements 7.1, 7.2, 7.3**
@given(
    pattern=st.from_regex(r"[a-zA-Z0-9_]+", fullmatch=True).map(re.escape),
    value=st.text(max_size=30),
    field=st.just("test_field"),
    record_index=st.integers(min_value=0, max_value=100),
)
@settings(max_examples=200)
def test_regex_correctness(
    pattern: str, value: str, field: str, record_index: int
) -> None:
    """Property 11: Regex validator correctness.

    Finding produced iff re.fullmatch returns None.

    **Validates: Requirements 7.1, 7.2, 7.3**
    """
    rule = Rule(
        name="r",
        field=field,
        type="regex",
        params={"pattern": pattern},
        severity=Severity.warning,
    )
    record = {field: value}
    findings = validate(record, record_index, rule)
    expected_match = re.fullmatch(pattern, value)
    if expected_match is None:
        assert len(findings) == 1
        assert findings[0].field == field
    else:
        assert len(findings) == 0
