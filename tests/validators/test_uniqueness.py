"""Tests for the uniqueness validator."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from policy_dq.models import Rule, Severity
from policy_dq.validators.uniqueness import validate

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rule(field: str | None = "id") -> Rule:
    return Rule(name="unique_id", field=field, type="unique", severity=Severity.warning)


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


def test_all_unique_returns_empty():
    records = [{"id": 1}, {"id": 2}, {"id": 3}]
    assert validate(records, _rule()) == []


def test_one_duplicate_returns_one_finding():
    records = [{"id": "a"}, {"id": "b"}, {"id": "a"}]
    findings = validate(records, _rule())
    assert len(findings) == 1
    assert findings[0].record_index == 2


def test_first_occurrence_not_flagged():
    records = [{"id": "x"}, {"id": "x"}]
    findings = validate(records, _rule())
    # Only the second occurrence (index 1) is flagged
    assert len(findings) == 1
    assert findings[0].record_index == 1


def test_last_two_of_three_are_duplicates():
    records = [{"id": "a"}, {"id": "b"}, {"id": "b"}]
    findings = validate(records, _rule())
    assert len(findings) == 1
    assert findings[0].record_index == 2


def test_all_three_same_value_two_findings():
    records = [{"id": "z"}, {"id": "z"}, {"id": "z"}]
    findings = validate(records, _rule())
    assert len(findings) == 2
    assert findings[0].record_index == 1
    assert findings[1].record_index == 2


def test_multiple_nulls_ignored():
    records = [{"id": None}, {"id": None}, {"id": None}]
    assert validate(records, _rule()) == []


def test_multiple_empty_strings_ignored():
    records = [{"id": ""}, {"id": ""}, {"id": ""}]
    assert validate(records, _rule()) == []


def test_mix_unique_and_duplicate():
    records = [{"id": "a"}, {"id": "b"}, {"id": "a"}, {"id": "c"}, {"id": "b"}]
    findings = validate(records, _rule())
    assert len(findings) == 2
    assert findings[0].record_index == 2
    assert findings[1].record_index == 4


def test_field_none_returns_empty():
    records = [{"id": "a"}, {"id": "a"}]
    assert validate(records, _rule(field=None)) == []


def test_empty_record_list_returns_empty():
    assert validate([], _rule()) == []


def test_finding_record_index_matches_duplicate_position():
    records = [{"id": 10}, {"id": 20}, {"id": 10}, {"id": 30}]
    findings = validate(records, _rule())
    assert len(findings) == 1
    assert findings[0].record_index == 2


def test_finding_severity_matches_rule():
    records = [{"id": "dup"}, {"id": "dup"}]
    rule = _rule()
    findings = validate(records, rule)
    assert findings[0].severity == Severity.warning


def test_finding_field_matches_rule_field():
    records = [{"id": "dup"}, {"id": "dup"}]
    findings = validate(records, _rule())
    assert findings[0].field == "id"


def test_finding_message_contains_value_and_index():
    records = [{"id": "abc"}, {"id": "abc"}]
    findings = validate(records, _rule())
    assert "abc" in findings[0].message
    assert "1" in findings[0].message


# ---------------------------------------------------------------------------
# Property-based test — Property 13
# ---------------------------------------------------------------------------


@given(
    field=st.just("id"),
    values=st.lists(
        st.one_of(
            st.text(min_size=1, max_size=10),
            st.none(),
            st.just(""),
        ),
        min_size=0,
        max_size=20,
    ),
)
@settings(max_examples=200)
def test_uniqueness_finding_count(field, values):
    """**Validates: Requirements 9.1, 9.2, 9.3**

    Feature: policy-dq, Property 13: Uniqueness validator Finding count
    D duplicate values beyond first → exactly D Findings (nulls/empty excluded).
    """
    rule = Rule(name="r", field=field, type="unique", severity=Severity.warning)
    records = [{field: v} for v in values]
    findings = validate(records, rule)

    # Count expected duplicates manually
    seen: set = set()
    expected = 0
    for v in values:
        if v is None or v == "":
            continue
        if v in seen:
            expected += 1
        else:
            seen.add(v)

    assert len(findings) == expected
