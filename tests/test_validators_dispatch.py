"""Tests for the validator dispatch table in validators/__init__.py."""

from policy_dq.validators import DATASET_LEVEL_TYPES, RECORD_LEVEL_TYPES, VALIDATORS


def test_all_six_rule_types_registered():
    """All six allowed rule types must be in VALIDATORS."""
    expected = {"required", "type_check", "regex", "range", "unique", "cross_field"}
    assert set(VALIDATORS.keys()) == expected


def test_all_values_are_callable():
    """Every entry in VALIDATORS must be a callable."""
    for rule_type, fn in VALIDATORS.items():
        assert callable(fn), f"VALIDATORS['{rule_type}'] is not callable"


def test_dataset_level_types_subset_of_validators():
    """DATASET_LEVEL_TYPES must be a subset of VALIDATORS keys."""
    assert DATASET_LEVEL_TYPES <= set(VALIDATORS.keys())


def test_record_level_types_subset_of_validators():
    """RECORD_LEVEL_TYPES must be a subset of VALIDATORS keys."""
    assert RECORD_LEVEL_TYPES <= set(VALIDATORS.keys())


def test_dataset_and_record_level_types_partition_validators():
    """DATASET_LEVEL_TYPES and RECORD_LEVEL_TYPES together cover all VALIDATORS keys."""
    assert DATASET_LEVEL_TYPES | RECORD_LEVEL_TYPES == set(VALIDATORS.keys())
    assert DATASET_LEVEL_TYPES & RECORD_LEVEL_TYPES == set()


def test_unique_is_dataset_level():
    """'unique' must be in DATASET_LEVEL_TYPES (needs all records)."""
    assert "unique" in DATASET_LEVEL_TYPES


def test_non_unique_validators_are_record_level():
    """All validators except 'unique' must be in RECORD_LEVEL_TYPES."""
    for rule_type in ("required", "type_check", "regex", "range", "cross_field"):
        assert rule_type in RECORD_LEVEL_TYPES, f"'{rule_type}' should be record-level"


def test_required_validator_callable_produces_findings():
    """Smoke test: required validator produces a Finding for a missing field."""
    from policy_dq.models import Rule, Severity

    fn = VALIDATORS["required"]
    rule = Rule(name="r", field="id", type="required", severity=Severity.error)
    findings = fn({}, 0, rule)
    assert len(findings) == 1
    assert findings[0].field == "id"


def test_unique_validator_callable_produces_findings():
    """Smoke test: unique validator produces a Finding for duplicate values."""
    from policy_dq.models import Rule, Severity

    fn = VALIDATORS["unique"]
    rule = Rule(name="r", field="id", type="unique", severity=Severity.warning)
    records = [{"id": "a"}, {"id": "a"}, {"id": "b"}]
    findings = fn(records, rule)
    assert len(findings) == 1
    assert findings[0].field == "id"
