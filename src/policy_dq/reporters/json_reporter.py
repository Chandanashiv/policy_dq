"""Reporter that serialises validation results to structured JSON output."""

from __future__ import annotations

import json
from pathlib import Path

from policy_dq.models import ValidationReport


def write(report: ValidationReport, output_dir: Path) -> Path:
    """Write a ValidationReport as a JSON file and return the output path.

    Output filename: <dataset_stem>_report.json
    Creates output_dir (including parents) if it does not exist.
    Uses model_dump_json with indent=2 for deterministic, human-readable output.
    Raises IOError with the target path if writing fails.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    dataset_stem = Path(report.dataset_path).stem
    output_path = output_dir / f"{dataset_stem}_report.json"

    # Use Pydantic's model_dump then json.dumps with sort_keys=True for determinism
    data = json.loads(report.model_dump_json())
    json_text = json.dumps(data, indent=2, sort_keys=True)

    try:
        output_path.write_text(json_text, encoding="utf-8")
    except OSError as exc:
        raise OSError(f"Failed to write JSON report to '{output_path}': {exc}") from exc

    return output_path
