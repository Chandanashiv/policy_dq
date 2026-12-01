"""Shared fixtures for validator tests."""

from __future__ import annotations

import pytest

from policy_dq.models import Rule, Severity


@pytest.fixture()
def required_rule() -> Rule:
    """A required-field Rule targeting field 'id' with error severity."""
    return Rule(
        name="id_required", field="id", type="required", severity=Severity.error
    )


@pytest.fixture()
def range_rule() -> Rule:
    """A range Rule targeting field 'age' (0-150) with warning severity."""
    return Rule(
        name="age_range",
        field="age",
        type="range",
        params={"min": 0, "max": 150},
        severity=Severity.warning,
    )


@pytest.fixture()
def regex_rule() -> Rule:
    """A regex Rule targeting field 'email' with a simple pattern."""
    return Rule(
        name="email_format",
        field="email",
        type="regex",
        params={"pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$"},
        severity=Severity.warning,
    )
