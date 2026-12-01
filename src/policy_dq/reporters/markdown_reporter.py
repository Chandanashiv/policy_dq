"""Reporter that formats validation results as a Markdown document."""

from __future__ import annotations

from pathlib import Path

from policy_dq.models import SEVERITY_ORDER, ValidationReport


def _build_markdown(report: ValidationReport) -> str:
    """Build the Markdown string for a ValidationReport using an explicit string builder.

    Uses no template engine — purely string concatenation for deterministic output.
    """
    lines: list[str] = []

    # --- Summary section ---
    lines.append(f"# Validation Report: {Path(report.dataset_path).name}")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append("| Field | Value |")
    lines.append("|---|---|")
    lines.append(f"| Dataset | `{report.dataset_path}` |")
    lines.append(f"| Policy | {report.policy_name} |")
    lines.append(f"| Total Records | {report.total_records} |")
    lines.append(f"| Status | {'✅ Passed' if report.passed else '❌ Failed'} |")

    # Severity counts in fixed order for determinism
    for severity in SEVERITY_ORDER:
        count = report.finding_counts.get(severity.value, 0)
        lines.append(f"| {severity.value.capitalize()} Findings | {count} |")

    lines.append("")

    if not report.findings:
        lines.append("## ✅ All Checks Passed")
        lines.append("")
        lines.append("No validation findings were produced.")
        lines.append("")
        return "\n".join(lines)

    # --- Findings table ---
    lines.append("## Findings")
    lines.append("")
    lines.append("| Severity | Rule | Field | Record | Message |")
    lines.append("|---|---|---|---|---|")

    # Iterate in severity order for determinism
    for severity in SEVERITY_ORDER:
        severity_findings = [f for f in report.findings if f.severity == severity]
        for finding in severity_findings:
            field_str = finding.field if finding.field is not None else "-"
            record_str = (
                str(finding.record_index) if finding.record_index is not None else "-"
            )
            # Escape pipe characters in message to avoid breaking Markdown table
            message_str = finding.message.replace("|", "\\|")
            lines.append(
                f"| {finding.severity.value.upper()} "
                f"| {finding.rule_name} "
                f"| {field_str} "
                f"| {record_str} "
                f"| {message_str} |"
            )

    lines.append("")
    return "\n".join(lines)


def write(report: ValidationReport, output_dir: Path) -> Path:
    """Write a ValidationReport as a Markdown file and return the output path.

    Output filename: <dataset_stem>_report.md
    Creates output_dir (including parents) if it does not exist.
    Output is deterministic: same report always produces identical bytes.
    Raises IOError with the target path if writing fails.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    dataset_stem = Path(report.dataset_path).stem
    output_path = output_dir / f"{dataset_stem}_report.md"

    markdown = _build_markdown(report)

    try:
        output_path.write_text(markdown, encoding="utf-8")
    except OSError as exc:
        raise OSError(
            f"Failed to write Markdown report to '{output_path}': {exc}"
        ) from exc

    return output_path
