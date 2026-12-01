# Policy-Driven Data Quality Validator

A Python application that validates CSV and JSON datasets against configurable YAML or JSON policies.

## Features

- CSV and JSON dataset parsing.
- YAML and JSON policy loading.
- Required-field validation.
- Data-type validation.
- Regular-expression validation.
- Numeric range validation.
- Duplicate and uniqueness detection.
- Cross-field validation.
- Configurable finding severity.
- Console, JSON, and Markdown reports.
- MCP policy retrieval using mock and stdio transports.
- Automated testing with pytest and Hypothesis.

## Requirements

- Python 3.11 or later
- uv package manager

## Installation

Install project dependencies:

```powershell
uv sync
```

## Running Validation

Validate a valid sample dataset:

```powershell
uv run policy-dq validate sample_data\valid_customers.csv --rules sample_rules\customer_rules.yaml --output-dir output
```

Validate a dataset containing errors:

```powershell
uv run policy-dq validate sample_data\invalid_customers.csv --rules sample_rules\customer_rules.yaml --output-dir output
```

## Summarize a Report

```powershell
uv run policy-dq summarize output\invalid_customers_report.json
```

## Command-Line Help

```powershell
uv run policy-dq --help
```

## Running Tests

```powershell
uv run pytest
```

## Code Quality

Run lint checks:

```powershell
uv run ruff check src tests
```

Check formatting:

```powershell
uv run ruff format --check src tests
```

## MCP Integration

The MCP client supports mock and stdio transports. It retrieves policies using the `get_policy` tool and validates rule types, regular expressions, cross-field expressions, and policy schemas before returning a validated Policy object.

## Reports

Validation generates JSON and Markdown reports containing dataset details, findings, severity counts, and pass/fail status.

## Technology Stack

- Python
- Pydantic
- PyYAML
- Typer
- MCP Python SDK
- pytest
- Hypothesis
- Ruff
- uv
- Kiro IDE
