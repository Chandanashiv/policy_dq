"""Loads and validates YAML/JSON policy rule files into typed model objects."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from policy_dq.models import Policy

# The complete set of valid rule type strings
ALLOWED_RULE_TYPES: frozenset[str] = frozenset(
    {"required", "type_check", "regex", "range", "unique", "cross_field"}
)


def _validate_rule_type(rule_dict: dict) -> None:
    """Raise ValueError if the rule's type field is not in ALLOWED_RULE_TYPES."""
    rule_type = rule_dict.get("type", "")
    if rule_type not in ALLOWED_RULE_TYPES:
        allowed = ", ".join(sorted(ALLOWED_RULE_TYPES))
        raise ValueError(
            f"Rule '{rule_dict.get('name', '<unnamed>')}' has unrecognised type "
            f"'{rule_type}'. Allowed types: {allowed}"
        )


def _validate_regex_pattern(rule_dict: dict) -> None:
    """Raise ValueError at load time if a regex rule has an invalid pattern."""
    if rule_dict.get("type") != "regex":
        return
    pattern = rule_dict.get("params", {}).get("pattern", "")
    try:
        re.compile(pattern)
    except re.error as exc:
        raise ValueError(
            f"Rule '{rule_dict.get('name', '<unnamed>')}' has an invalid regex "
            f"pattern '{pattern}': {exc}"
        ) from exc


def _validate_cross_field_expression(rule_dict: dict) -> None:
    """Raise ValueError at load time if a cross_field rule has an invalid expression."""
    if rule_dict.get("type") != "cross_field":
        return
    expression = rule_dict.get("params", {}).get("expression", "")
    if not expression:
        raise ValueError(
            f"Rule '{rule_dict.get('name', '<unnamed>')}' is a cross_field rule "
            f"but has no 'expression' in params."
        )
    try:
        ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ValueError(
            f"Rule '{rule_dict.get('name', '<unnamed>')}' has an invalid "
            f"cross_field expression '{expression}': {exc}"
        ) from exc


def load_policy(source: str | Path) -> Policy:
    """Load a Policy from a local YAML or JSON file.

    Supported extensions: .yaml, .yml, .json
    Raises FileNotFoundError if the file does not exist.
    Raises ValueError for parse errors, schema violations, unrecognised rule types,
    invalid regex patterns, or invalid cross_field expressions.
    """
    path = Path(source)
    if not path.exists():
        raise FileNotFoundError(f"Rules file not found: {path}")

    suffix = path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise ValueError(f"Failed to parse YAML file '{path}': {exc}") from exc
    elif suffix == ".json":
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Failed to parse JSON file '{path}': {exc}") from exc
    else:
        raise ValueError(
            f"Unsupported rules file extension '{suffix}' for '{path}'. "
            f"Supported: .yaml, .yml, .json"
        )

    if not isinstance(raw, dict):
        raise ValueError(  # noqa: TRY004
            f"Rules file '{path}' must contain a top-level object, "
            f"got {type(raw).__name__}"
        )

    # Validate each rule before passing to Pydantic so we can produce
    # rule-nameâ€“scoped error messages.
    for rule_dict in raw.get("rules", []):
        if not isinstance(rule_dict, dict):
            continue
        _validate_rule_type(rule_dict)
        _validate_regex_pattern(rule_dict)
        _validate_cross_field_expression(rule_dict)

    try:
        return Policy.model_validate(raw)
    except ValidationError as exc:
        # Surface the first validation error with the rule name when available
        first = exc.errors()[0]
        loc = " -> ".join(str(l) for l in first["loc"])
        raise ValueError(
            f"Policy validation failed in '{path}' at '{loc}': {first['msg']}"
        ) from exc
