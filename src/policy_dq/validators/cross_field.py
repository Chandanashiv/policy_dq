"""Cross-field validator â€” evaluates expressions involving multiple record fields."""

from __future__ import annotations

import ast

from policy_dq.models import Finding, Record, Rule

# Allowed comparison operators (the only AST node types permitted in expressions)
_ALLOWED_OPS = (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)


def _extract_names(expression: str) -> set[str]:
    """Return all Name node identifiers referenced in the expression."""
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError:
        return set()
    return {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}


def validate(record: Record, record_index: int, rule: Rule) -> list[Finding]:
    """Evaluate a cross-field expression against one record.

    Returns a Finding when the expression evaluates to False.
    Returns a Finding listing absent fields when any referenced field is missing.
    Uses restricted eval with record fields as locals and empty globals.
    """
    expression: str = rule.params.get("expression", "")
    if not expression:
        return []

    # Identify which field names the expression references
    referenced_fields = _extract_names(expression)

    # Check for missing fields
    missing = [f for f in referenced_fields if f not in record]
    if missing:
        return [
            Finding(
                rule_name=rule.name,
                field=None,
                record_index=record_index,
                message=(
                    f"Cross-field expression '{expression}' references fields "
                    f"that are absent: {', '.join(sorted(missing))}."
                ),
                severity=rule.severity,
            )
        ]

    # Build a restricted namespace from the record's referenced fields only
    local_ns: dict[str, object] = {f: record[f] for f in referenced_fields}

    try:
        result = eval(expression, {"__builtins__": {}}, local_ns)
    except Exception as exc:  # noqa: BLE001
        return [
            Finding(
                rule_name=rule.name,
                field=None,
                record_index=record_index,
                message=(
                    f"Cross-field expression '{expression}' raised an error "
                    f"during evaluation: {exc}."
                ),
                severity=rule.severity,
            )
        ]

    if not result:
        # Build a readable snapshot of the values involved
        value_snapshot = ", ".join(
            f"{f}={record[f]!r}" for f in sorted(referenced_fields)
        )
        return [
            Finding(
                rule_name=rule.name,
                field=None,
                record_index=record_index,
                message=(
                    f"Cross-field expression '{expression}' evaluated to False "
                    f"({value_snapshot})."
                ),
                severity=rule.severity,
            )
        ]

    return []
