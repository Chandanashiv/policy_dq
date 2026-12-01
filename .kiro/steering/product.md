# Product: policy_dq

## Purpose

policy_dq is a Policy-Driven Data Quality Validator. It validates structured datasets (CSV or JSON) against configurable business and data-quality rules, then produces structured reports of every violation found.

## Target Users

- **Data engineers** who need to validate pipeline inputs and outputs as part of CI/CD workflows.
- **Data stewards** who define and enforce data-quality policies across teams.
- **Python developers** who want to embed data-quality checks directly in scripts or applications.

## Primary Use Cases

1. Run `policy-dq validate` in a CI pipeline to gate a data job on quality; fail the pipeline when findings reach a configured severity threshold.
2. Load a shared policy from an MCP server so that quality rules are governed centrally and consumed by multiple pipelines without file duplication.
3. Import the Python API (`from policy_dq import validate`) to validate a dataset programmatically and inspect the `ValidationReport` in code.
4. Run `policy-dq summarize <report.json>` to re-display a previously saved report without re-running validation.

## Success Criteria

- All six validator types (required, type_check, regex, range, unique, cross_field) correctly identify violations and produce no false positives for valid data.
- The CLI exits with code `0` for a clean dataset, `1` when findings meet or exceed the severity threshold, and `2` for any input or configuration error.
- JSON and Markdown reports are byte-for-byte identical across repeated runs on the same input.
- The Python API is independently importable and usable without the CLI.
- MCP rule loading works end-to-end and is fully testable without a live MCP server.
