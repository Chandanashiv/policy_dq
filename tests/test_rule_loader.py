"""Tests for rule_loader.load_policy â€” unit tests and property-based tests."""

from __future__ import annotations

import json
import os
import re
import tempfile

import pytest
import yaml
from hypothesis import given, settings
from hypothesis import strategies as st

from policy_dq.models import Policy, Rule, Severity
from policy_dq.rule_loader import load_policy

# ---------------------------------------------------------------------------
# Hypothesis strategies
# ---------------------------------------------------------------------------

SAFE_RULE_TYPES = ["required", "type_check", "range", "unique"]

st_rule = st.builds(
    Rule,
    name=st.text(
        min_size=1,
        max_size=20,
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters="_- "
        ),
    ),
    field=st.text(
        min_size=1,
        max_size=15,
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters="_"
        ),
    ),
    type=st.sampled_from(SAFE_RULE_TYPES),
    severity=st.sampled_from(list(Severity)),
)


def st_policy() -> st.SearchStrategy[Policy]:
    return st.builds(
        Policy,
        name=st.text(
            min_size=1,
            max_size=30,
            alphabet=st.characters(
                whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters="_- "
            ),
        ),
        rules=st.lists(st_rule, min_size=1, max_size=3),
    )


# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


def test_load_valid_yaml_policy(tmp_path: pytest.TempPathFactory) -> None:
    """Load a YAML file with two rules; check name, rule count, names and types."""
    policy_data = {
        "name": "my-policy",
        "rules": [
            {"name": "rule-required", "field": "email", "type": "required"},
            {
                "name": "rule-range",
                "field": "age",
                "type": "range",
                "params": {"min": 0, "max": 120},
            },
        ],
    }
    p = tmp_path / "policy.yaml"
    p.write_text(yaml.dump(policy_data), encoding="utf-8")

    policy = load_policy(p)

    assert policy.name == "my-policy"
    assert len(policy.rules) == 2
    assert policy.rules[0].name == "rule-required"
    assert policy.rules[0].type == "required"
    assert policy.rules[1].name == "rule-range"
    assert policy.rules[1].type == "range"


def test_load_valid_json_policy(tmp_path: pytest.TempPathFactory) -> None:
    """Load a JSON file with two rules; check name, rule count, names and types."""
    policy_data = {
        "name": "my-policy",
        "rules": [
            {"name": "rule-required", "field": "email", "type": "required"},
            {
                "name": "rule-range",
                "field": "age",
                "type": "range",
                "params": {"min": 0, "max": 120},
            },
        ],
    }
    p = tmp_path / "policy.json"
    p.write_text(json.dumps(policy_data), encoding="utf-8")

    policy = load_policy(p)

    assert policy.name == "my-policy"
    assert len(policy.rules) == 2
    assert policy.rules[0].name == "rule-required"
    assert policy.rules[0].type == "required"
    assert policy.rules[1].name == "rule-range"
    assert policy.rules[1].type == "range"


def test_severity_defaults_to_warning(tmp_path: pytest.TempPathFactory) -> None:
    """A rule without a severity field defaults to Severity.warning."""
    policy_data = {
        "name": "p",
        "rules": [{"name": "r", "field": "x", "type": "required"}],
    }
    p = tmp_path / "policy.yaml"
    p.write_text(yaml.dump(policy_data), encoding="utf-8")

    policy = load_policy(p)
    assert policy.rules[0].severity == Severity.warning


def test_explicit_severity_respected(tmp_path: pytest.TempPathFactory) -> None:
    """A rule with severity: error keeps that severity after loading."""
    policy_data = {
        "name": "p",
        "rules": [{"name": "r", "field": "x", "type": "required", "severity": "error"}],
    }
    p = tmp_path / "policy.yaml"
    p.write_text(yaml.dump(policy_data), encoding="utf-8")

    policy = load_policy(p)
    assert policy.rules[0].severity == Severity.error


def test_missing_file_raises_file_not_found(tmp_path: pytest.TempPathFactory) -> None:
    """Absent file raises FileNotFoundError whose message contains the path."""
    missing = tmp_path / "ghost.yaml"

    with pytest.raises(FileNotFoundError, match=re.escape(str(missing))):
        load_policy(missing)


def test_invalid_yaml_syntax_raises_value_error(
    tmp_path: pytest.TempPathFactory,
) -> None:
    """Malformed YAML raises ValueError."""
    p = tmp_path / "bad.yaml"
    p.write_text("name: :\n  bad: [unclosed", encoding="utf-8")

    with pytest.raises(ValueError):
        load_policy(p)


def test_invalid_json_syntax_raises_value_error(
    tmp_path: pytest.TempPathFactory,
) -> None:
    """Malformed JSON raises ValueError."""
    p = tmp_path / "bad.json"
    p.write_text("{name: not valid json}", encoding="utf-8")

    with pytest.raises(ValueError):
        load_policy(p)


def test_unsupported_extension_raises_value_error(
    tmp_path: pytest.TempPathFactory,
) -> None:
    """A .txt file raises ValueError mentioning the extension."""
    p = tmp_path / "policy.txt"
    p.write_text("name: p\nrules: []\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"\.txt"):
        load_policy(p)


def test_unrecognised_rule_type_raises_value_error(
    tmp_path: pytest.TempPathFactory,
) -> None:
    """An unknown rule type raises ValueError containing the type and listing allowed types."""
    policy_data = {
        "name": "p",
        "rules": [{"name": "r", "field": "x", "type": "foobar"}],
    }
    p = tmp_path / "policy.yaml"
    p.write_text(yaml.dump(policy_data), encoding="utf-8")

    with pytest.raises(ValueError, match="foobar"):
        load_policy(p)


def test_invalid_regex_pattern_raises_value_error(
    tmp_path: pytest.TempPathFactory,
) -> None:
    """A regex rule with an invalid pattern raises ValueError mentioning the pattern."""
    policy_data = {
        "name": "p",
        "rules": [
            {
                "name": "r",
                "field": "code",
                "type": "regex",
                "params": {"pattern": "["},
            }
        ],
    }
    p = tmp_path / "policy.yaml"
    p.write_text(yaml.dump(policy_data), encoding="utf-8")

    with pytest.raises(ValueError, match=r"\["):
        load_policy(p)


def test_invalid_cross_field_expression_raises_value_error(
    tmp_path: pytest.TempPathFactory,
) -> None:
    """A cross_field rule with an invalid expression raises ValueError mentioning it."""
    policy_data = {
        "name": "p",
        "rules": [
            {
                "name": "r",
                "field": "end_date",
                "type": "cross_field",
                "params": {"expression": "end_date ><< start_date"},
            }
        ],
    }
    p = tmp_path / "policy.yaml"
    p.write_text(yaml.dump(policy_data), encoding="utf-8")

    with pytest.raises(ValueError, match="end_date ><< start_date"):
        load_policy(p)


def test_missing_policy_name_raises_value_error(
    tmp_path: pytest.TempPathFactory,
) -> None:
    """A policy dict without a 'name' key raises ValueError."""
    policy_data = {
        "rules": [{"name": "r", "field": "x", "type": "required"}],
    }
    p = tmp_path / "policy.yaml"
    p.write_text(yaml.dump(policy_data), encoding="utf-8")

    with pytest.raises(ValueError):
        load_policy(p)


# ---------------------------------------------------------------------------
# Property-based tests
# ---------------------------------------------------------------------------


# Feature: policy-dq, Property 4: Policy JSON round-trip
@given(policy=st_policy())
@settings(max_examples=200)
def test_policy_json_round_trip(policy: Policy) -> None:
    """Serialising a Policy to JSON and back yields an identical Policy."""
    serialised = policy.model_dump_json()
    restored = Policy.model_validate(json.loads(serialised))
    assert restored == policy


# Feature: policy-dq, Property 5: Policy YAML round-trip
@given(policy=st_policy())
@settings(max_examples=200, deadline=None)
def test_policy_yaml_round_trip(policy: Policy) -> None:
    """Writing a Policy to a YAML file and loading it back yields an identical Policy."""
    data = policy.model_dump(mode="json")
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        yaml.dump(data, f)
        fname = f.name
    try:
        restored = load_policy(fname)
        assert restored == policy
    finally:
        os.unlink(fname)


# Feature: policy-dq, Property 6: Format equivalence
@given(policy=st_policy())
@settings(max_examples=200, deadline=None)
def test_format_equivalence(policy: Policy) -> None:
    """A Policy loaded from JSON equals the same Policy loaded from YAML."""
    json_data = json.loads(policy.model_dump_json())
    yaml_data = policy.model_dump(mode="json")

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        json.dump(json_data, f)
        json_fname = f.name

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        yaml.dump(yaml_data, f)
        yaml_fname = f.name

    try:
        from_json = load_policy(json_fname)
        from_yaml = load_policy(yaml_fname)
        assert from_json == from_yaml
    finally:
        os.unlink(json_fname)
        os.unlink(yaml_fname)


# Feature: policy-dq, Property 7: Severity default
@given(
    name=st.text(
        min_size=1,
        max_size=20,
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters="_- "
        ),
    ),
    field=st.text(
        min_size=1,
        max_size=10,
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters="_"
        ),
    ),
    rule_type=st.sampled_from(["required", "type_check", "range", "unique"]),
)
@settings(max_examples=100)
def test_severity_default(name: str, field: str, rule_type: str) -> None:
    """A Rule constructed without an explicit severity defaults to Severity.warning."""
    rule = Rule(name=name, field=field, type=rule_type)
    assert rule.severity == Severity.warning


# Feature: policy-dq, Property 20: Unrecognised rule type raises ValueError
@given(
    bad_type=st.text(min_size=1, max_size=20).filter(
        lambda t: (
            t
            not in {"required", "type_check", "regex", "range", "unique", "cross_field"}
        )
    )
)
@settings(max_examples=100)
def test_unrecognised_rule_type_raises(bad_type: str) -> None:
    """Any type string not in ALLOWED_RULE_TYPES must raise ValueError containing that string."""
    policy_dict = {
        "name": "test",
        "rules": [{"name": "r1", "type": bad_type, "field": "x"}],
    }
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        yaml.dump(policy_dict, f)
        fname = f.name
    try:
        with pytest.raises(ValueError, match=re.escape(bad_type)):
            load_policy(fname)
    finally:
        os.unlink(fname)
