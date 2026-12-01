# Implementation Plan: policy-dq — Policy-Driven Data Quality Validator

## Overview

Implement the `policy_dq` Python package from scratch, following the layered architecture defined in the design document. Tasks proceed bottom-up: project scaffolding → data models → parsers → rule loader → MCP client → validators → reporters → API → CLI → tests → package wiring. Each task is small enough to validate early and builds directly on the previous ones.

## Tasks

- [x] 1. Scaffold project structure and package skeleton
  - Verify/create `src/policy_dq/` with the flat module layout from the design
  - Create stub files for every module: `models.py`, `parsers.py`, `rule_loader.py`, `mcp_client.py`, `api.py`, `cli.py`, `__init__.py`
  - Create stub `validators/` sub-package: `__init__.py`, `required.py`, `type_check.py`, `regex_check.py`, `range_check.py`, `uniqueness.py`, `cross_field.py`
  - Create stub `reporters/` sub-package: `__init__.py`, `console.py`, `json_reporter.py`, `markdown_reporter.py`
  - Add `tests/` directory tree with empty `conftest.py` and sub-directories `validators/` and `reporters/`
  - Ensure `pyproject.toml` at workspace root declares `policy_dq` as the package, lists runtime dependencies (`pydantic>=2`, `typer`, `pyyaml`, `mcp`), and dev dependencies (`pytest`, `hypothesis`, `pytest-cov`)
  - _Requirements: 17.7_

- [x] 2. Implement data models
  - [x] 2.1 Implement `models.py`
    - Define `Severity` str-enum with `info`, `warning`, `error` members and `SEVERITY_ORDER` list
    - Define `Rule` Pydantic v2 model with `name`, `field`, `type`, `params`, `severity` fields and default `severity=warning`
    - Define `Policy` Pydantic v2 model with `name` and `rules` fields
    - Define `Record` as `dict[str, object]` type alias
    - Define `Finding` Pydantic v2 model with `rule_name`, `field`, `record_index`, `message`, `severity`
    - Define `ValidationReport` Pydantic v2 model with `model_validator` that derives `passed` and `finding_counts` from `findings`
    - Add full type annotations on all fields
    - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.5_

  - [ ]* 2.2 Write property test for ValidationReport invariants
    - **Property 15: ValidationReport invariants** — for any list of Findings, `passed == (len(findings) == 0)` and `finding_counts[s] == sum(1 for f in findings if f.severity == s)`
    - **Validates: Requirements 11.3, 11.4**
    - File: `tests/test_models.py`

- [x] 3. Implement CSV and JSON parsers
  - [x] 3.1 Implement `parsers.py` — `parse_csv`
    - Use `csv.DictReader` with `encoding="utf-8-sig"` to strip BOM
    - Return `list[Record]`; raise `FileNotFoundError` for absent path; raise `ValueError` on `csv.Error`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [x] 3.2 Implement `parsers.py` — `parse_json`
    - Read file and call `json.loads`; wrap single dict in list; validate each element is a dict
    - Raise `FileNotFoundError` for absent path; raise `ValueError` for bad JSON or non-object elements
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

  - [ ]* 3.3 Write property test for CSV parsing preserves structure
    - **Property 1: CSV parsing preserves structure** — N data rows and K header columns → list of exactly N Records each with exactly K keys
    - **Validates: Requirements 1.1**
    - File: `tests/test_parsers.py`

  - [ ]* 3.4 Write property test for JSON array round-trip
    - **Property 2: JSON array round-trip preserves content** — write list of dicts to JSON file, parse, result equals original
    - **Validates: Requirements 2.1**
    - File: `tests/test_parsers.py`

  - [ ]* 3.5 Write property test for JSON single-object wrapping
    - **Property 3: JSON single-object wrapping** — single top-level dict → list of exactly one Record equal to original
    - **Validates: Requirements 2.2**
    - File: `tests/test_parsers.py`

- [x] 4. Implement Rule Loader
  - [x] 4.1 Implement `rule_loader.py` — `load_policy`
    - Support `.yaml`, `.yml`, `.json` extensions
    - Pass raw dict through `Policy.model_validate()`; surface schema errors as `ValueError` with rule name
    - Add `field_validator` on `Rule.type` checking membership in allowed set; raise `ValueError` listing value and allowed types
    - Validate regex patterns in `regex` rules at load time; raise `ValueError` on invalid pattern
    - Validate cross-field expression syntax at load time; raise `ValueError` on invalid expression
    - Raise `FileNotFoundError` for absent file; `ValueError` for parse errors
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 7.4, 10.5, 20.4_

  - [ ]* 4.2 Write property test for Policy JSON round-trip
    - **Property 4: Policy JSON round-trip** — `model_dump_json()` then `Policy.model_validate(json.loads(...))` returns equal Policy
    - **Validates: Requirements 18.1**
    - File: `tests/test_rule_loader.py`

  - [ ]* 4.3 Write property test for Policy YAML round-trip
    - **Property 5: Policy YAML round-trip** — serialise to YAML then `load_policy()` returns equal Policy
    - **Validates: Requirements 18.2**
    - File: `tests/test_rule_loader.py`

  - [ ]* 4.4 Write property test for Format equivalence
    - **Property 6: Format equivalence** — loading same Policy from JSON and YAML representations produces equal Policy objects
    - **Validates: Requirements 18.3**
    - File: `tests/test_rule_loader.py`

  - [ ]* 4.5 Write property test for Severity default
    - **Property 7: Severity default** — Rule dict missing `severity` → `severity == Severity.warning`
    - **Validates: Requirements 3.6**
    - File: `tests/test_rule_loader.py`

  - [ ]* 4.6 Write property test for Unrecognised rule type raises ValueError
    - **Property 20: Unrecognised rule type raises ValueError** — any `type` not in allowed set → `ValueError` message contains the type string and lists allowed types
    - **Validates: Requirements 20.4, 3.3**
    - File: `tests/test_rule_loader.py`

- [x] 5. Implement MCP Client
  - [x] 5.1 Implement `mcp_client.py`
    - Define abstract `Transport` base class with `call_tool(tool_name, arguments) -> dict`
    - Implement `StdioTransport` wrapping the `mcp` SDK subprocess/stdio transport
    - Implement `MockTransport` accepting canned responses (including `ConnectionError` values) for use in tests
    - Implement `MCPClient.fetch_policy(source_id)` — calls `call_tool("get_policy", {"id": source_id})`, deserialises with `Policy.model_validate()`, applies same schema validation as Rule Loader
    - Raise `ConnectionError` for transport failures, `RuntimeError` for server error responses
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6_

  - [ ]* 5.2 Write unit tests for MCP Client with MockTransport
    - Test successful `fetch_policy` with canned response
    - Test `ConnectionError` raised when transport raises `ConnectionError`
    - Test `RuntimeError` raised on server error response
    - Test schema validation error on malformed policy from server
    - File: `tests/test_mcp_client.py`
    - _Requirements: 4.3, 4.4, 4.5, 4.6_

- [x] 6. Checkpoint — verify models, parsers, rule loader, MCP client
  - Ensure all tests pass, ask the user if questions arise.

- [x] 7. Implement Required Field Validator
  - [x] 7.1 Implement `validators/required.py` — `validate(record, record_index, rule) -> list[Finding]`
    - Produce one Finding when field is absent, `None`, or empty string
    - Produce no Findings when field holds a non-empty non-None value
    - _Requirements: 5.1, 5.2, 5.3_

  - [ ]* 7.2 Write property test for required validator — missing or empty triggers Finding
    - **Property 8: Required validator — missing or empty triggers Finding** — absent/None/empty → exactly one Finding
    - **Validates: Requirements 5.1, 5.2**
    - File: `tests/validators/test_required.py`

  - [ ]* 7.3 Write property test for required validator — non-empty produces no Finding
    - **Property 9: Required validator — non-empty produces no Finding**
    - **Validates: Requirements 5.3**
    - File: `tests/validators/test_required.py`

- [x] 8. Implement Type Check Validator
  - [x] 8.1 Implement `validators/type_check.py` — `validate(record, record_index, rule) -> list[Finding]`
    - Support types: `integer`, `float`, `date` (with format param), `boolean` (case-insensitive `true/false/1/0/yes/no`)
    - Produce Finding when value cannot be parsed; produce no Finding when value matches or when field is absent
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6_

  - [ ]* 8.2 Write property test for type check validator correctness
    - **Property 10: Type check validator correctness** — Finding iff value cannot be parsed as the specified type
    - **Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.5**
    - File: `tests/validators/test_type_check.py`

- [x] 9. Implement Regex Check Validator
  - [x] 9.1 Implement `validators/regex_check.py` — `validate(record, record_index, rule) -> list[Finding]`
    - Use `re.fullmatch(pattern, value)`; produce Finding when no match; produce no Finding when field absent
    - _Requirements: 7.1, 7.2, 7.3_

  - [ ]* 9.2 Write property test for regex validator correctness
    - **Property 11: Regex validator correctness** — Finding iff `re.fullmatch(pattern, value)` returns `None`
    - **Validates: Requirements 7.1, 7.2**
    - File: `tests/validators/test_regex.py`

- [x] 10. Implement Range Check Validator
  - [x] 10.1 Implement `validators/range_check.py` — `validate(record, record_index, rule) -> list[Finding]`
    - Produce Finding when value < `min` or value > `max` (inclusive bounds); skip absent bound
    - Produce Finding when value cannot be parsed as numeric; produce no Finding when field absent
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7_

  - [ ]* 10.2 Write property test for range validator correctness
    - **Property 12: Range validator correctness** — Finding iff value outside `[min, max]`; values within range produce no Finding
    - **Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5**
    - File: `tests/validators/test_range.py`

- [x] 11. Implement Uniqueness Validator
  - [x] 11.1 Implement `validators/uniqueness.py` — `validate(records, rule) -> list[Finding]`
    - Scan all records; produce one Finding per duplicate value beyond the first occurrence (null/empty excluded)
    - _Requirements: 9.1, 9.2, 9.3_

  - [ ]* 11.2 Write property test for uniqueness validator Finding count
    - **Property 13: Uniqueness validator Finding count** — D duplicate values beyond first → exactly D Findings
    - **Validates: Requirements 9.1, 9.2, 9.3**
    - File: `tests/validators/test_uniqueness.py`

- [x] 12. Implement Cross-Field Validator
  - [x] 12.1 Implement `validators/cross_field.py` — `validate(record, record_index, rule) -> list[Finding]`
    - Evaluate `expression` using restricted `eval` with record fields as local namespace and empty globals
    - Produce Finding when expression evaluates to `False`; produce Finding listing absent fields when any referenced field is missing
    - Support operators `==`, `!=`, `<`, `<=`, `>`, `>=`
    - _Requirements: 10.1, 10.2, 10.3, 10.4_

  - [ ]* 12.2 Write property test for cross-field validator correctness
    - **Property 14: Cross-field validator correctness** — Finding iff expression evaluates to `False` over field values
    - **Validates: Requirements 10.1, 10.2, 10.4**
    - File: `tests/validators/test_cross_field.py`

- [x] 13. Wire validator dispatch table
  - Implement `validators/__init__.py` with `VALIDATORS` dict mapping rule types to validator functions
  - Separate record-level validators (`required`, `type_check`, `regex`, `range`, `cross_field`) from dataset-level (`unique`)
  - Export `VALIDATORS` for use by `api.py`
  - _Requirements: 17.4_

- [x] 14. Checkpoint — verify all six validators and dispatch table
  - Ensure all tests pass, ask the user if questions arise.

- [x] 15. Implement Console Reporter
  - [x] 15.1 Implement `reporters/console.py` — `render(report: ValidationReport) -> str`
    - Print summary line with dataset path, total record count, total finding count
    - Group and sort Findings by severity order `error → warning → info`
    - Format each Finding as `[SEVERITY] rule_name | field | record #N | message`
    - Print "all checks passed" message when no Findings
    - _Requirements: 12.1, 12.2, 12.3, 12.4_

  - [ ]* 15.2 Write property test for console reporter contains required fields
    - **Property 19: Console reporter contains required fields** — output contains dataset path, record count, finding count, and each Finding's severity/rule_name/field/record_index/message
    - **Validates: Requirements 12.1, 12.2**
    - File: `tests/reporters/test_console.py`

- [x] 16. Implement JSON Reporter
  - [x] 16.1 Implement `reporters/json_reporter.py` — `write(report: ValidationReport, output_dir: Path) -> Path`
    - Use `report.model_dump_json(indent=2)` with `sort_keys=True`
    - Write to `<output_dir>/<dataset_stem>_report.json`; create directories with `mkdir(parents=True, exist_ok=True)`
    - Raise `IOError` with target path on write failure
    - _Requirements: 13.1, 13.2, 13.3, 13.4, 13.5_

  - [ ]* 16.2 Write property test for JSON reporter determinism
    - **Property 16: JSON reporter determinism** — calling reporter twice on the same report produces byte-for-byte identical output
    - **Validates: Requirements 13.4, 19.2**
    - File: `tests/reporters/test_json_reporter.py`

- [x] 17. Implement Markdown Reporter
  - [x] 17.1 Implement `reporters/markdown_reporter.py` — `write(report: ValidationReport, output_dir: Path) -> Path`
    - Build output with an explicit string builder (no template engine)
    - Include summary section: dataset path, policy name, record count, finding counts by severity
    - When Findings exist: include table with columns Severity, Rule, Field, Record, Message
    - When no Findings: include "✅ All checks passed" section
    - Write to `<output_dir>/<dataset_stem>_report.md`; create directories as needed
    - _Requirements: 14.1, 14.2, 14.3, 14.4_

  - [ ]* 17.2 Write property test for Markdown reporter determinism
    - **Property 17: Markdown reporter determinism** — calling reporter twice on the same report produces byte-for-byte identical output
    - **Validates: Requirements 14.5, 19.3**
    - File: `tests/reporters/test_markdown_reporter.py`

- [x] 18. Implement Python API (`api.py`)
  - [x] 18.1 Implement `load_dataset(path: str | Path) -> list[Record]`
    - Dispatch to `parse_csv` or `parse_json` based on file extension
    - _Requirements: 17.3_

  - [x] 18.2 Implement `load_policy(source: str | Path, transport=None) -> Policy`
    - Try local file first (supports `.yaml`, `.yml`, `.json`); if path does not exist, treat as MCP source identifier and delegate to `MCPClient(transport)`
    - _Requirements: 17.2_

  - [x] 18.3 Implement `validate(dataset_path, rules_source, output_dir=None, severity_threshold="error", transport=None) -> ValidationReport`
    - Orchestrate: `load_dataset` → `load_policy` → record-level validators → dataset-level validators → accumulate findings → construct `ValidationReport`
    - Write JSON and Markdown reports when `output_dir` is not `None`
    - Return `ValidationReport`
    - _Requirements: 17.1, 17.4, 17.5, 17.6_

  - [ ]* 18.4 Write property test for validation determinism
    - **Property 18: Validation determinism** — calling `api.validate()` twice with identical inputs produces identical `ValidationReport` objects
    - **Validates: Requirements 19.1**
    - File: `tests/test_api.py`

- [x] 19. Expose public API via `__init__.py`
  - Re-export `validate`, `load_policy`, `load_dataset` from `src/policy_dq/__init__.py`
  - Verify `from policy_dq import validate` works
  - _Requirements: 17.7_

- [x] 20. Checkpoint — verify reporters and API
  - Ensure all tests pass, ask the user if questions arise.

- [x] 21. Implement CLI (`cli.py`)
  - [x] 21.1 Implement `validate` command
    - Accept `input_file: Path`, `--rules`, `--output-dir` (default `.`), `--severity-threshold` (default `error`, allowed: `info`/`warning`/`error`)
    - Delegate to `api.validate()`; print console summary to stdout
    - Exit `0` when no findings at or above threshold; exit `1` when findings at or above threshold; exit `2` on any exception (print to stderr)
    - _Requirements: 15.1, 15.2, 15.3, 15.4, 15.5, 15.6, 15.7, 15.8_

  - [x] 21.2 Implement `summarize` command
    - Accept `report_file: Path`; load JSON into `ValidationReport`; print console summary
    - Exit `2` on missing file, invalid JSON, or schema mismatch
    - _Requirements: 16.1, 16.2, 16.3, 16.4_

- [x] 22. Write CLI integration tests
  - [ ]* 22.1 Write CLI integration tests for `validate` command
    - Use Typer `CliRunner` with prepared fixture CSV and JSON files plus policy YAML files
    - Test exit codes `0`, `1`, `2` for clean run, findings above threshold, and missing file respectively
    - Test `--severity-threshold` option
    - Test report files are written to `--output-dir`
    - File: `tests/test_cli.py`
    - _Requirements: 15.1, 15.2, 15.3, 15.4, 15.5, 15.6, 15.7_

  - [ ]* 22.2 Write CLI integration tests for `summarize` command
    - Test successful summary from a valid JSON report fixture
    - Test exit `2` on absent file and on malformed JSON
    - File: `tests/test_cli.py`
    - _Requirements: 16.1, 16.2, 16.3, 16.4_

- [x] 23. Write shared test fixtures (`conftest.py`)
  - Populate `tests/conftest.py` with shared pytest fixtures: `tmp_dir`, `sample_policy`, `sample_records`, `sample_csv_file`, `sample_json_file`
  - Add `tests/validators/conftest.py` and `tests/reporters/conftest.py` with sub-package fixtures as needed
  - _Requirements: (supports all test tasks)_

- [x] 24. Final checkpoint — full test suite green
  - Ensure all tests pass with `uv run pytest --tb=short -q`
  - Ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP; core implementation tasks are never optional
- Property tests use Hypothesis (`@given`, `@settings(max_examples=200)`) with tag comments linking to design properties
- Each property test file contains a comment `# Feature: policy-dq, Property N: <title>` per test
- `cross_field` expressions use restricted `eval` with empty globals; expression syntax is validated at rule-load time
- `Uniqueness` is a dataset-level validator; all others are record-level — `api.py` separates these before dispatching
- `model_dump_json(indent=2)` with `sort_keys=True` guarantees deterministic JSON output
- Run tests with `uv run pytest --tb=short -q` (single execution, no watch mode)

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["2.2", "3.1", "3.2"] },
    { "id": 3, "tasks": ["3.3", "3.4", "3.5", "4.1"] },
    { "id": 4, "tasks": ["4.2", "4.3", "4.4", "4.5", "4.6", "5.1"] },
    { "id": 5, "tasks": ["5.2"] },
    { "id": 6, "tasks": ["6"] },
    { "id": 7, "tasks": ["7.1", "8.1", "9.1", "10.1", "11.1", "12.1"] },
    { "id": 8, "tasks": ["7.2", "7.3", "8.2", "9.2", "10.2", "11.2", "12.2", "13"] },
    { "id": 9, "tasks": ["14"] },
    { "id": 10, "tasks": ["15.1", "16.1", "17.1"] },
    { "id": 11, "tasks": ["15.2", "16.2", "17.2", "18.1", "18.2"] },
    { "id": 12, "tasks": ["18.3"] },
    { "id": 13, "tasks": ["18.4", "19"] },
    { "id": 14, "tasks": ["20"] },
    { "id": 15, "tasks": ["21.1", "21.2"] },
    { "id": 16, "tasks": ["23"] },
    { "id": 17, "tasks": ["22.1", "22.2"] },
    { "id": 18, "tasks": ["24"] }
  ]
}
```
