"""Uniqueness validator — detects duplicate non-null field values across all records."""

from __future__ import annotations

from policy_dq.models import Finding, Record, Rule


def validate(records: list[Record], rule: Rule) -> list[Finding]:
    """Return one Finding per duplicate value beyond the first occurrence.

    Null (None) and empty-string values are excluded from uniqueness checks.
    One Finding is produced for each record that is a duplicate (i.e., the first
    occurrence is not flagged, but every subsequent occurrence is).
    """
    field = rule.field
    if field is None:
        return []

    seen: set[object] = set()
    findings: list[Finding] = []

    for index, record in enumerate(records):
        value = record.get(field)

        # Skip null/empty — uniqueness of null is required validator's concern
        if value is None or value == "":
            continue

        if value in seen:
            findings.append(
                Finding(
                    rule_name=rule.name,
                    field=field,
                    record_index=index,
                    message=(
                        f"Field '{field}' value '{value}' is not unique "
                        f"(duplicate at record index {index})."
                    ),
                    severity=rule.severity,
                )
            )
        else:
            seen.add(value)

    return findings
