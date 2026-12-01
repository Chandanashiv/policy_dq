"""Required field validator â€” flags absent, None, or empty-string field values."""

from __future__ import annotations

from policy_dq.models import Finding, Record, Rule


def validate(record: Record, record_index: int, rule: Rule) -> list[Finding]:
    """Return a Finding if the targeted field is absent, None, or an empty string.

    Returns an empty list when the field holds any non-empty, non-None value.
    """
    field = rule.field
    if field is None:
        return []

    value = record.get(field)
    if value is None or value == "":
        return [
            Finding(
                rule_name=rule.name,
                field=field,
                record_index=record_index,
                message=f"Required field '{field}' is missing or empty.",
                severity=rule.severity,
            )
        ]
    return []
