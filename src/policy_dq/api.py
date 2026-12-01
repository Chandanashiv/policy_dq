"""Public Python API for programmatic access to the policy_dq validation engine."""

from __future__ import annotations

from pathlib import Path

from policy_dq.mcp_client import MCPClient, Transport
from policy_dq.models import Policy, Record, ValidationReport
from policy_dq.parsers import parse_csv, parse_json
from policy_dq.reporters import json_reporter, markdown_reporter
from policy_dq.rule_loader import load_policy as _load_policy_from_file
from policy_dq.validators import DATASET_LEVEL_TYPES, VALIDATORS


def load_dataset(path: str | Path) -> list[Record]:
    """Load a dataset from a CSV or JSON file and return a list of Records.

    Dispatches to parse_csv for .csv files and parse_json for .json files.
    Raises FileNotFoundError if the file does not exist.
    Raises ValueError for unsupported file extensions or parse errors.
    """
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return parse_csv(path)
    if suffix == ".json":
        return parse_json(path)
    raise ValueError(
        f"Unsupported dataset file extension '{suffix}' for '{path}'. "
        f"Supported: .csv, .json"
    )


def load_policy(
    source: str | Path,
    transport: Transport | None = None,
) -> Policy:
    """Load a Policy from a local file or an MCP source identifier.

    If `source` is a path to an existing file (.yaml, .yml, .json), loads it
    via the rule loader. Otherwise treats `source` as an MCP source identifier
    and delegates to MCPClient using the provided transport.

    Raises FileNotFoundError if a file path is given but does not exist.
    Raises ValueError for schema or parse errors.
    Raises ConnectionError / RuntimeError for MCP transport failures.
    Raises ValueError if no transport is provided for an MCP source.
    """
    source_path = Path(source)

    # If it looks like a file path and exists, load locally
    if (
        source_path.suffix.lower() in {".yaml", ".yml", ".json"}
        and source_path.exists()
    ):
        return _load_policy_from_file(source_path)

    # If the path has a known extension but the file is missing, surface a clear error
    if source_path.suffix.lower() in {".yaml", ".yml", ".json"}:
        raise FileNotFoundError(f"Rules file not found: {source_path}")

    # Treat as MCP source identifier
    if transport is None:
        raise ValueError(
            f"Cannot load policy from MCP source '{source}': no transport provided. "
            f"Pass a Transport instance via the transport= argument."
        )
    client = MCPClient(transport=transport)
    return client.fetch_policy(str(source))


def validate(
    dataset_path: str | Path,
    rules_source: str | Path,
    output_dir: str | Path | None = None,
    severity_threshold: str = "error",
    transport: Transport | None = None,
) -> ValidationReport:
    """Validate a dataset against a policy and return a ValidationReport.

    Orchestrates the full pipeline:
    1. Load the dataset (CSV or JSON)
    2. Load the policy (local file or MCP source)
    3. Run record-level validators against each record
    4. Run dataset-level validators against all records
    5. Construct a ValidationReport
    6. Write JSON and Markdown reports to output_dir if provided
    7. Return the ValidationReport

    Args:
        dataset_path: Path to the input CSV or JSON file.
        rules_source: Path to a YAML/JSON policy file, or an MCP source identifier.
        output_dir: Directory to write JSON and Markdown reports. None = no files written.
        severity_threshold: Minimum severity level for CLI exit-code purposes (unused
            by this function; the caller inspects findings). Defaults to "error".
        transport: Optional MCP transport for fetching remote policies.

    Returns:
        A fully populated ValidationReport.

    Raises:
        FileNotFoundError: if dataset_path or rules_source file is missing.
        ValueError: for unsupported file formats or policy schema errors.
        ConnectionError / RuntimeError: for MCP transport failures.
    """
    dataset_path = Path(dataset_path)

    # Step 1: Load dataset
    records = load_dataset(dataset_path)

    # Step 2: Load policy
    policy = load_policy(rules_source, transport=transport)

    # Step 3 & 4: Run validators, accumulating findings in stable order
    findings = []

    # Separate record-level and dataset-level rules
    record_level_rules = [r for r in policy.rules if r.type not in DATASET_LEVEL_TYPES]
    dataset_level_rules = [r for r in policy.rules if r.type in DATASET_LEVEL_TYPES]

    # Record-level: iterate records in index order, rules in policy order
    for record_index, record in enumerate(records):
        for rule in record_level_rules:
            validator_fn = VALIDATORS[rule.type]
            findings.extend(validator_fn(record, record_index, rule))

    # Dataset-level: each rule gets all records
    for rule in dataset_level_rules:
        validator_fn = VALIDATORS[rule.type]
        findings.extend(validator_fn(records, rule))

    # Step 5: Construct ValidationReport
    report = ValidationReport(
        dataset_path=str(dataset_path),
        policy_name=policy.name,
        total_records=len(records),
        findings=findings,
    )

    # Step 6: Write reports if output_dir is specified
    if output_dir is not None:
        output_dir = Path(output_dir)
        json_reporter.write(report, output_dir)
        markdown_reporter.write(report, output_dir)

    return report
