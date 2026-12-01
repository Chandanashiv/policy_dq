"""Typer-based CLI entry-point exposing `validate` and `summarize` commands."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from pydantic import ValidationError

from policy_dq import api
from policy_dq.models import SEVERITY_ORDER, Severity, ValidationReport
from policy_dq.reporters import console

app = typer.Typer(help="Policy-Driven Data Quality Validator")


def _meets_threshold(report: ValidationReport, threshold: Severity) -> bool:
    """Return True if any finding severity is >= the threshold in SEVERITY_ORDER.

    SEVERITY_ORDER is [error, warning, info], so a lower index = higher severity.
    A finding meets the threshold when its index <= the threshold's index.
    """
    threshold_index = SEVERITY_ORDER.index(threshold)
    return any(
        SEVERITY_ORDER.index(f.severity) <= threshold_index for f in report.findings
    )


@app.command()
def validate(
    input_file: Path = typer.Argument(..., help="Path to the CSV or JSON dataset."),  # noqa: B008
    rules: str = typer.Option(
        ...,
        "--rules",
        help="Path to a rules file (.yaml/.yml/.json) or MCP source identifier.",
    ),
    output_dir: Path = typer.Option(  # noqa: B008
        Path("."), "--output-dir", help="Directory to write JSON and Markdown reports."
    ),
    severity_threshold: str = typer.Option(
        "error",
        "--severity-threshold",
        help="Exit 1 when findings reach this severity (info|warning|error).",
    ),
) -> None:
    """Validate a dataset against a policy and write reports."""
    try:
        threshold = Severity(severity_threshold)
    except ValueError:
        typer.echo(
            f"Invalid --severity-threshold '{severity_threshold}'. "
            f"Allowed values: info, warning, error.",
            err=True,
        )
        raise typer.Exit(2)

    try:
        report = api.validate(
            dataset_path=input_file,
            rules_source=rules,
            output_dir=output_dir,
            severity_threshold=severity_threshold,
        )
    except Exception as exc:  # noqa: BLE001
        typer.echo(str(exc), err=True)
        raise typer.Exit(2)

    typer.echo(console.render(report))

    if _meets_threshold(report, threshold):
        raise typer.Exit(1)
    raise typer.Exit(0)


@app.command()
def summarize(
    report_file: Path = typer.Argument(  # noqa: B008
        ..., help="Path to a previously generated JSON report."
    ),
) -> None:
    """Re-display a previously generated validation report."""
    try:
        text = report_file.read_text(encoding="utf-8")
        data = json.loads(text)
        report = ValidationReport.model_validate(data)
    except FileNotFoundError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2)
    except (json.JSONDecodeError, ValidationError, Exception) as exc:  # noqa: BLE001
        typer.echo(f"Failed to load report '{report_file}': {exc}", err=True)
        raise typer.Exit(2)

    typer.echo(console.render(report))
