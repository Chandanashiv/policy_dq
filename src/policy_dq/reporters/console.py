"""Reporter that prints a human-readable validation summary to the terminal."""

from __future__ import annotations

from policy_dq.models import SEVERITY_ORDER, ValidationReport


def render(report: ValidationReport) -> str:
    """Format a ValidationReport as a human-readable console string.

    Summary line contains dataset path, total record count, and total finding count.
    Findings are grouped and sorted by severity: error → warning → info.
    Each finding is formatted as: [SEVERITY] rule_name | field | record #N | message
    When there are no findings, a "all checks passed" message is included.

    Returns the formatted string (does NOT print — caller decides where to send it).
    """
    lines: list[str] = []

    total_findings = len(report.findings)
    lines.append(
        f"Dataset: {report.dataset_path} | "
        f"Records: {report.total_records} | "
        f"Findings: {total_findings}"
    )

    if total_findings == 0:
        lines.append("✅ All checks passed.")
        return "\n".join(lines)

    # Group findings by severity in SEVERITY_ORDER (error → warning → info)
    for severity in SEVERITY_ORDER:
        severity_findings = [f for f in report.findings if f.severity == severity]
        for finding in severity_findings:
            field_str = finding.field if finding.field is not None else "-"
            record_str = (
                f"record #{finding.record_index}"
                if finding.record_index is not None
                else "-"
            )
            lines.append(
                f"[{finding.severity.value.upper()}] "
                f"{finding.rule_name} | {field_str} | {record_str} | {finding.message}"
            )

    return "\n".join(lines)
