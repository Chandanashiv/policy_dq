"""Regex check validator — verifies field values match a full regex pattern."""

from __future__ import annotations

import re

from policy_dq.models import Finding, Record, Rule


def validate(record: Record, record_index: int, rule: Rule) -> list[Finding]:
    """Return a Finding if the field value does not fully match the pattern.

    Uses re.fullmatch so the entire value must match.
    Returns an empty list when the field is absent or the value is None.
    The pattern must already be valid (validated at load time by rule_loader).
    """
    field = rule.field
    if field is None or field not in record:
        return []

    value = record[field]
    if value is None:
        return []

    pattern: str = rule.params.get("pattern", "")
    if not pattern:
        return []  # No pattern — nothing to check

    str_value = str(value)
    if re.fullmatch(pattern, str_value) is None:
        return [
            Finding(
                rule_name=rule.name,
                field=field,
                record_index=record_index,
                message=(
                    f"Field '{field}' value '{str_value}' does not match "
                    f"pattern '{pattern}'."
                ),
                severity=rule.severity,
            )
        ]
    return []
