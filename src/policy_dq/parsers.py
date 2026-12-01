"""Parsers for loading datasets from CSV and JSON sources."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from policy_dq.models import Record


def parse_csv(path: str | Path) -> list[Record]:
    """Parse a CSV file into a list of Records.

    Uses utf-8-sig encoding to strip BOM automatically.
    Returns an empty list for header-only or empty files.
    Raises FileNotFoundError if the file does not exist.
    Raises ValueError if the CSV cannot be parsed.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")
    try:
        with path.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            return [dict(row) for row in reader]
    except csv.Error as exc:
        raise ValueError(f"Failed to parse CSV file '{path}': {exc}") from exc


def parse_json(path: str | Path) -> list[Record]:
    """Parse a JSON file into a list of Records.

    Accepts a top-level array of objects or a single top-level object.
    A single object is wrapped in a list and returned as one Record.
    Raises FileNotFoundError if the file does not exist.
    Raises ValueError for invalid JSON syntax or unsupported top-level structure.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"JSON file not found: {path}")
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Failed to parse JSON file '{path}': {exc}") from exc

    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        for i, item in enumerate(data):
            if not isinstance(item, dict):
                raise ValueError(  # noqa: TRY004
                    f"JSON file '{path}': element at index {i} is not an object "
                    f"(got {type(item).__name__})"
                )
        return data
    raise ValueError(
        f"JSON file '{path}': top-level value must be an object or array of objects "
        f"(got {type(data).__name__})"
    )
