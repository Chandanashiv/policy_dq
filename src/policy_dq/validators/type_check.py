"""Type check validator â€” verifies field values can be parsed as a specified type."""

from __future__ import annotations

from datetime import datetime

from policy_dq.models import Finding, Record, Rule

_BOOLEAN_TRUE_VALUES = {"true", "1", "yes"}
_BOOLEAN_FALSE_VALUES = {"false", "0", "no"}
_BOOLEAN_VALUES = _BOOLEAN_TRUE_VALUES | _BOOLEAN_FALSE_VALUES


def _can_parse(value: object, type_name: str, params: dict) -> bool:
    """Return True if value can be parsed as type_name, False otherwise."""
    str_val = str(value).strip()
    if type_name == "integer":
        try:
            int(str_val)
            return True
        except (ValueError, OverflowError):
            return False
    if type_name == "float":
        try:
            float(str_val)
            return True
        except (ValueError, OverflowError):
            return False
    if type_name == "date":
        fmt = params.get("format", "%Y-%m-%d")
        try:
            datetime.strptime(str_val, fmt)
            return True
        except ValueError:
            return False
    if type_name == "boolean":
        return str_val.lower() in _BOOLEAN_VALUES
    # Unknown type_name â€” treat as unparseable
    return False


def validate(record: Record, record_index: int, rule: Rule) -> list[Finding]:
    """Return a Finding if the field value cannot be parsed as the specified type.

    Returns an empty list when the field is absent (presence is required validator's
    concern) or when the value is None.
    """
    field = rule.field
    if field is None or field not in record:
        return []

    value = record[field]
    if value is None:
        return []

    type_name: str = rule.params.get("type", "") or rule.params.get("type_name", "")

    if not type_name:
        return []  # No type specified â€” nothing to check

    if not _can_parse(value, type_name, rule.params):
        return [
            Finding(
                rule_name=rule.name,
                field=field,
                record_index=record_index,
                message=(
                    f"Field '{field}' value '{value}' cannot be parsed as type '{type_name}'."
                ),
                severity=rule.severity,
            )
        ]
    return []
