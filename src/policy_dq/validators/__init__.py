"""validators sub-package — dispatch table mapping rule types to validator functions."""

from __future__ import annotations

from collections.abc import Callable

from policy_dq.validators import (
    cross_field,
    range_check,
    regex_check,
    required,
    type_check,
    uniqueness,
)

# Record-level validators: signature (record, record_index, rule) -> list[Finding]
# Dataset-level validators: signature (records, rule) -> list[Finding]
# api.py separates these before dispatch.

VALIDATORS: dict[str, Callable] = {
    "required": required.validate,
    "type_check": type_check.validate,
    "regex": regex_check.validate,
    "range": range_check.validate,
    "unique": uniqueness.validate,
    "cross_field": cross_field.validate,
}

# Dataset-level rule types require all records at once
DATASET_LEVEL_TYPES: frozenset[str] = frozenset({"unique"})

# Record-level rule types operate on one record at a time
RECORD_LEVEL_TYPES: frozenset[str] = frozenset(VALIDATORS.keys()) - DATASET_LEVEL_TYPES

__all__ = ["DATASET_LEVEL_TYPES", "RECORD_LEVEL_TYPES", "VALIDATORS"]
