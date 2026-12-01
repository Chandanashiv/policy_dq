"""Range check validator — enforces numeric min/max bounds on field values."""

from __future__ import annotations

from policy_dq.models import Finding, Record, Rule


def validate(record: Record, record_index: int, rule: Rule) -> list[Finding]:
    """Return a Finding when a numeric field value falls outside [min, max].

    Also produces a Finding when the value cannot be parsed as a number.
    Returns an empty list when the field is absent or the value is None.
    min and max are both inclusive. Either bound may be omitted.
    """
    field = rule.field
    if field is None or field not in record:
        return []

    value = record[field]
    if value is None:
        return []

    # Attempt to parse as float (covers both int and float)
    try:
        numeric = float(str(value).strip())
    except (ValueError, TypeError):
        return [
            Finding(
                rule_name=rule.name,
                field=field,
                record_index=record_index,
                message=(
                    f"Field '{field}' value '{value}' cannot be parsed as a number."
                ),
                severity=rule.severity,
            )
        ]

    min_val = rule.params.get("min")
    max_val = rule.params.get("max")

    if min_val is not None and numeric < float(min_val):
        return [
            Finding(
                rule_name=rule.name,
                field=field,
                record_index=record_index,
                message=(
                    f"Field '{field}' value {numeric} is below minimum {min_val}."
                ),
                severity=rule.severity,
            )
        ]

    if max_val is not None and numeric > float(max_val):
        return [
            Finding(
                rule_name=rule.name,
                field=field,
                record_index=record_index,
                message=(f"Field '{field}' value {numeric} exceeds maximum {max_val}."),
                severity=rule.severity,
            )
        ]

    return []
