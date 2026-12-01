"""policy_dq – Policy-Driven Data Quality Validator.

Public API — importable directly from the top-level package:

    from policy_dq import validate, load_policy, load_dataset
"""

from __future__ import annotations

from policy_dq.api import load_dataset, load_policy, validate

__all__ = ["load_dataset", "load_policy", "validate"]
