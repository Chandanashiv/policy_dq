"""Tests that the public API is importable from the top-level policy_dq package.

Requirement 17.7: THE API SHALL be importable from the top-level `policy_dq`
package (e.g., `from policy_dq import validate`).
"""

from __future__ import annotations

import inspect


def test_validate_importable_from_top_level() -> None:
    """validate is importable directly from policy_dq."""
    from policy_dq import validate

    assert callable(validate)


def test_load_policy_importable_from_top_level() -> None:
    """load_policy is importable directly from policy_dq."""
    from policy_dq import load_policy

    assert callable(load_policy)


def test_load_dataset_importable_from_top_level() -> None:
    """load_dataset is importable directly from policy_dq."""
    from policy_dq import load_dataset

    assert callable(load_dataset)


def test_all_contains_public_names() -> None:
    """__all__ exposes exactly the three public API names."""
    import policy_dq

    assert set(policy_dq.__all__) == {"validate", "load_policy", "load_dataset"}


def test_top_level_symbols_are_same_as_api_module() -> None:
    """The top-level re-exports are the same objects as those in api.py."""
    import policy_dq
    from policy_dq import api

    assert policy_dq.validate is api.validate
    assert policy_dq.load_policy is api.load_policy
    assert policy_dq.load_dataset is api.load_dataset


def test_validate_has_correct_signature() -> None:
    """validate() exposes the full signature specified in Req 17.1."""
    from policy_dq import validate

    sig = inspect.signature(validate)
    params = list(sig.parameters)
    assert "dataset_path" in params
    assert "rules_source" in params
    assert "output_dir" in params
    assert "severity_threshold" in params
    assert "transport" in params


def test_load_policy_has_source_and_transport_params() -> None:
    """load_policy() signature matches Req 17.2."""
    from policy_dq import load_policy

    sig = inspect.signature(load_policy)
    params = list(sig.parameters)
    assert "source" in params
    assert "transport" in params


def test_load_dataset_has_path_param() -> None:
    """load_dataset() signature matches Req 17.3."""
    from policy_dq import load_dataset

    sig = inspect.signature(load_dataset)
    assert "path" in sig.parameters
