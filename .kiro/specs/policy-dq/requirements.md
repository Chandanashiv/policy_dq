# Requirements Document

## Introduction

policy_dq is a Policy-Driven Data Quality Validator written in Python 3.11+. It validates structured CSV and JSON datasets against configurable business and data-quality rules loaded from local YAML/JSON files or from an MCP-backed source. The system produces console summaries, JSON reports, and Markdown reports, and exits with a non-zero code when validation findings meet or exceed a configurable severity threshold.

The system is composed of modular subsystems: Parsers, Validators, Rule_Loader, MCP_Client, Reporters, CLI, and Models. Business logic is kept out of CLI functions and exposed through a first-class Python API.

## Glossary

- **Dataset**: A structured collection of records loaded from a CSV or JSON input file.
- **Record**: A single row (CSV) or top-level object (JSON) within a Dataset.
- **Rule**: A single data-quality or business constraint defined in a rules file or supplied by an MCP source. Each Rule has a name, a field target, a type, optional parameters, and a severity level.
- **Policy**: A named collection of Rules that together express the data-quality expectations for a Dataset.
- **Finding**: A single validation failure produced when a Record does not satisfy a Rule.
- **Severity**: A categorical level assigned to a Rule — one of `info`, `warning`, or `error`.
- **Severity_Threshold**: The minimum Severity level at which the CLI exits with a non-zero code.
- **Validation_Report**: The structured output produced after running all Rules against a Dataset. Contains summary statistics and all Findings.
- **Parser**: The subsystem responsible for reading input files and returning a list of Records.
- **Validator**: A function or class that evaluates one Rule against one or more Records and returns zero or more Findings.
- **Rule_Loader**: The subsystem responsible for reading a Policy from a local YAML or JSON file.
- **MCP_Client**: The subsystem responsible for fetching a Policy from a remote MCP source.
- **Reporter**: The subsystem responsible for serialising a Validation_Report to console, JSON, or Markdown.
- **CLI**: The command-line interface entry point built with Typer.
- **API**: The importable Python interface that exposes validation functionality without requiring the CLI.

---

## Requirements

### Requirement 1: Parse CSV Input Files

**User Story:** As a data engineer, I want to load records from a CSV file, so that I can validate tabular data against my policy.

#### Acceptance Criteria

1. WHEN a valid CSV file path is provided, THE Parser SHALL read the file and return a list of Records, where each Record maps column headers to string values.
2. WHEN a CSV file has a byte-order mark (BOM), THE Parser SHALL strip the BOM and parse the file correctly.
3. IF the CSV file path does not exist, THEN THE Parser SHALL raise a `FileNotFoundError` with a message that includes the file path.
4. IF the CSV file is empty or contains only a header row with no data rows, THEN THE Parser SHALL return an empty list of Records.
5. IF the CSV file is malformed and cannot be parsed, THEN THE Parser SHALL raise a `ValueError` with a descriptive message.

---

### Requirement 2: Parse JSON Input Files

**User Story:** As a data engineer, I want to load records from a JSON file, so that I can validate JSON datasets against my policy.

#### Acceptance Criteria

1. WHEN a valid JSON file containing a top-level array of objects is provided, THE Parser SHALL return a list of Records, where each Record maps field names to their native Python values.
2. WHEN a valid JSON file containing a single top-level object is provided, THE Parser SHALL wrap it in a list and return one Record.
3. IF the JSON file path does not exist, THEN THE Parser SHALL raise a `FileNotFoundError` with a message that includes the file path.
4. IF the JSON file contains invalid JSON syntax, THEN THE Parser SHALL raise a `ValueError` with a descriptive message.
5. IF the JSON file contains a top-level value that is neither an object nor an array of objects, THEN THE Parser SHALL raise a `ValueError` with a descriptive message.

---

### Requirement 3: Load Rules from Local Files

**User Story:** As a data engineer, I want to load my validation policy from a local YAML or JSON file, so that I can version-control my rules alongside my data pipelines.

#### Acceptance Criteria

1. WHEN a valid YAML rules file is provided, THE Rule_Loader SHALL parse it and return a Policy containing one or more Rules.
2. WHEN a valid JSON rules file is provided, THE Rule_Loader SHALL parse it and return a Policy containing one or more Rules.
3. THE Rule_Loader SHALL validate every Rule against the Rule schema defined in Models and raise a `ValueError` for any Rule that fails schema validation, including the Rule name and the validation error in the message.
4. IF the rules file path does not exist, THEN THE Rule_Loader SHALL raise a `FileNotFoundError` with a message that includes the file path.
5. IF the rules file contains invalid YAML or JSON syntax, THEN THE Rule_Loader SHALL raise a `ValueError` with a descriptive message.
6. THE Rule_Loader SHALL accept rule files where the `severity` field is omitted, defaulting omitted severity to `warning`.

---

### Requirement 4: Load Rules from MCP Source

**User Story:** As a data platform engineer, I want to fetch validation rules from a central MCP server, so that I can share and govern policies across multiple pipelines without duplicating files.

#### Acceptance Criteria

1. WHEN a valid MCP source identifier is provided, THE MCP_Client SHALL connect to the MCP server and fetch the Policy associated with that identifier.
2. WHEN the MCP server returns a Policy, THE MCP_Client SHALL deserialise it into the same Policy model used by the Rule_Loader.
3. IF the MCP server is unreachable, THEN THE MCP_Client SHALL raise a `ConnectionError` with the server address and a descriptive message.
4. IF the MCP server returns an error response, THEN THE MCP_Client SHALL raise a `RuntimeError` with the server-provided error message.
5. THE MCP_Client SHALL be testable without a live MCP server by accepting a configurable transport layer, so that tests can inject a mock transport.
6. THE MCP_Client SHALL apply the same Rule schema validation as the Rule_Loader and raise a `ValueError` for any Rule that fails validation.

---

### Requirement 5: Required Field Validator

**User Story:** As a data steward, I want to flag records where a required field is absent or empty, so that I can ensure mandatory data is always present.

#### Acceptance Criteria

1. WHEN a Record is missing a field named in a `required` Rule, THE Validator SHALL produce a Finding for that Record and Rule.
2. WHEN a Record contains a field named in a `required` Rule but the value is an empty string or `None`, THE Validator SHALL produce a Finding for that Record and Rule.
3. WHEN a Record contains a field named in a `required` Rule with a non-empty value, THE Validator SHALL produce no Finding for that Record and Rule.

---

### Requirement 6: Type Check Validator

**User Story:** As a data steward, I want to verify that field values conform to expected types, so that downstream systems receive well-typed data.

#### Acceptance Criteria

1. WHEN a `type_check` Rule specifies type `integer` and a Record's field value cannot be parsed as an integer, THE Validator SHALL produce a Finding.
2. WHEN a `type_check` Rule specifies type `float` and a Record's field value cannot be parsed as a float, THE Validator SHALL produce a Finding.
3. WHEN a `type_check` Rule specifies type `date` with a format string and a Record's field value does not match that format, THE Validator SHALL produce a Finding.
4. WHEN a `type_check` Rule specifies type `boolean` and a Record's field value is not one of `true`, `false`, `1`, `0`, `yes`, `no` (case-insensitive), THE Validator SHALL produce a Finding.
5. WHEN a Record's field value conforms to the expected type, THE Validator SHALL produce no Finding.
6. WHEN a Record is missing a field targeted by a `type_check` Rule, THE Validator SHALL produce no Finding (field presence is the concern of the Required_Field_Validator).

---

### Requirement 7: Regex Check Validator

**User Story:** As a data steward, I want to enforce that string fields match a regular expression pattern, so that values conform to expected formats such as email addresses or identifiers.

#### Acceptance Criteria

1. WHEN a `regex` Rule is defined with a pattern and a Record's field value does not match the full pattern, THE Validator SHALL produce a Finding.
2. WHEN a Record's field value matches the full pattern, THE Validator SHALL produce no Finding.
3. WHEN a Record is missing the targeted field, THE Validator SHALL produce no Finding.
4. IF the Rule contains an invalid regular expression pattern, THEN THE Validator SHALL raise a `ValueError` at rule-load time with the pattern and the regex error.

---

### Requirement 8: Numeric Range Validator

**User Story:** As a data steward, I want to enforce minimum and maximum bounds on numeric fields, so that out-of-range values are flagged before they propagate.

#### Acceptance Criteria

1. WHEN a `range` Rule specifies a `min` value and a Record's numeric field value is less than `min`, THE Validator SHALL produce a Finding.
2. WHEN a `range` Rule specifies a `max` value and a Record's numeric field value is greater than `max`, THE Validator SHALL produce a Finding.
3. WHEN a Record's numeric field value is within the inclusive range `[min, max]`, THE Validator SHALL produce no Finding.
4. WHEN a `range` Rule omits `min`, THE Validator SHALL skip the lower-bound check.
5. WHEN a `range` Rule omits `max`, THE Validator SHALL skip the upper-bound check.
6. WHEN a Record's field value cannot be parsed as a number, THE Validator SHALL produce a Finding stating the value is not numeric.
7. WHEN a Record is missing the targeted field, THE Validator SHALL produce no Finding.

---

### Requirement 9: Uniqueness Validator

**User Story:** As a data steward, I want to detect duplicate values in a field across all records, so that primary-key or unique-identifier constraints are enforced.

#### Acceptance Criteria

1. WHEN a `unique` Rule targets a field and two or more Records share the same non-null value for that field, THE Validator SHALL produce one Finding per duplicate occurrence beyond the first.
2. WHEN all Records have distinct non-null values for the targeted field, THE Validator SHALL produce no Findings.
3. WHEN multiple Records have a null or empty value for the targeted field, THE Validator SHALL produce no Findings (null uniqueness is the concern of the Required_Field_Validator).

---

### Requirement 10: Cross-Field Validator

**User Story:** As a data steward, I want to enforce relationships between fields within the same record, so that logical consistency constraints such as `end_date >= start_date` are verified.

#### Acceptance Criteria

1. WHEN a `cross_field` Rule specifies an `expression` and a Record's field values cause the expression to evaluate to `False`, THE Validator SHALL produce a Finding that includes the expression and the actual field values.
2. WHEN a Record's field values cause the expression to evaluate to `True`, THE Validator SHALL produce no Finding.
3. WHEN a Record is missing one or more fields referenced in the expression, THE Validator SHALL produce a Finding stating which fields are absent.
4. THE Validator SHALL support the comparison operators `==`, `!=`, `<`, `<=`, `>`, and `>=` in expressions, with field names on either side.
5. IF the expression syntax is invalid, THEN THE Validator SHALL raise a `ValueError` at rule-load time with the expression and a descriptive error.

---

### Requirement 11: Validation Report Model

**User Story:** As a data engineer, I want a structured validation report, so that I can programmatically inspect findings and integrate quality checks into automated pipelines.

#### Acceptance Criteria

1. THE Models SHALL define a `Finding` with fields: `rule_name` (str), `field` (str or None), `record_index` (int or None), `message` (str), and `severity` (Severity).
2. THE Models SHALL define a `ValidationReport` with fields: `dataset_path` (str), `policy_name` (str), `total_records` (int), `findings` (list of Finding), `finding_counts` (dict mapping Severity to int), and `passed` (bool).
3. THE `ValidationReport.passed` field SHALL be `True` when `findings` is empty, and `False` otherwise.
4. THE `ValidationReport.finding_counts` field SHALL contain the count of Findings at each Severity level and SHALL be derived deterministically from the `findings` list.
5. THE Models SHALL be implemented using Pydantic v2 with full type annotations.

---

### Requirement 12: Console Reporter

**User Story:** As a data engineer, I want a readable console summary after validation, so that I can quickly understand the quality of a dataset during development.

#### Acceptance Criteria

1. WHEN a `ValidationReport` is provided, THE Reporter SHALL print a summary line containing the dataset path, total record count, and total finding count.
2. WHEN there are Findings in the report, THE Reporter SHALL print each Finding's severity, rule name, field, record index, and message.
3. WHEN the report contains no Findings, THE Reporter SHALL print a message indicating that the dataset passed all rules.
4. THE Reporter SHALL group and sort Findings by severity in the order `error`, `warning`, `info`.

---

### Requirement 13: JSON Reporter

**User Story:** As a data engineer, I want to save validation results to a JSON file, so that I can feed findings into dashboards or downstream quality checks.

#### Acceptance Criteria

1. WHEN an output directory path and a `ValidationReport` are provided, THE Reporter SHALL write a JSON file named `<dataset_stem>_report.json` to the output directory.
2. THE JSON file SHALL contain all fields of the `ValidationReport` model serialised to JSON-compatible types.
3. THE Reporter SHALL create the output directory if it does not already exist.
4. THE JSON output SHALL be deterministic: given the same `ValidationReport`, the same bytes SHALL be written every time.
5. IF writing the file fails due to a permissions or IO error, THEN THE Reporter SHALL raise an `IOError` with the target path and a descriptive message.

---

### Requirement 14: Markdown Reporter

**User Story:** As a data engineer, I want to save a human-readable Markdown report, so that I can review findings in documentation systems or pull request comments.

#### Acceptance Criteria

1. WHEN an output directory path and a `ValidationReport` are provided, THE Reporter SHALL write a Markdown file named `<dataset_stem>_report.md` to the output directory.
2. THE Markdown file SHALL include a summary section with dataset path, policy name, record count, and finding counts by severity.
3. WHEN there are Findings, THE Markdown file SHALL include a table with columns: Severity, Rule, Field, Record, and Message.
4. WHEN there are no Findings, THE Markdown file SHALL include a section stating that all checks passed.
5. THE Markdown output SHALL be deterministic: given the same `ValidationReport`, the same bytes SHALL be written every time.

---

### Requirement 15: CLI — validate Command

**User Story:** As a data engineer, I want a `policy-dq validate` command, so that I can run validation from the terminal as part of a CI/CD pipeline.

#### Acceptance Criteria

1. THE CLI SHALL expose a command `policy-dq validate <input-file> --rules <rules-source> --output-dir <path>`.
2. WHEN the `--output-dir` option is omitted, THE CLI SHALL default to writing reports to the current working directory.
3. WHEN validation completes with no Findings at or above the Severity_Threshold, THE CLI SHALL exit with code `0`.
4. WHEN validation produces one or more Findings at or above the Severity_Threshold, THE CLI SHALL exit with code `1`.
5. THE CLI SHALL accept a `--severity-threshold` option with allowed values `info`, `warning`, and `error`, defaulting to `error`.
6. THE CLI SHALL print the console summary to stdout regardless of the exit code.
7. IF the input file or rules source does not exist, THEN THE CLI SHALL print an error message to stderr and exit with code `2`.
8. THE CLI SHALL delegate all parsing, rule loading, validation, and reporting to the API layer; the CLI function itself SHALL contain no business logic.

---

### Requirement 16: CLI — summarize Command

**User Story:** As a data engineer, I want a `policy-dq summarize <report.json>` command, so that I can re-display a previously generated report without re-running validation.

#### Acceptance Criteria

1. THE CLI SHALL expose a command `policy-dq summarize <report-file>`.
2. WHEN a valid JSON report file is provided, THE CLI SHALL load the `ValidationReport` and print the console summary to stdout.
3. IF the report file does not exist, THEN THE CLI SHALL print an error message to stderr and exit with code `2`.
4. IF the report file contains invalid JSON or does not conform to the `ValidationReport` schema, THEN THE CLI SHALL print an error message to stderr and exit with code `2`.

---

### Requirement 17: Python API

**User Story:** As a Python developer, I want a clean programmatic API, so that I can embed policy-dq validation in my own scripts and pipelines without using the CLI.

#### Acceptance Criteria

1. THE API SHALL expose a `validate` function with the signature `validate(dataset_path: str | Path, rules_source: str | Path, output_dir: str | Path | None = None, severity_threshold: str = "error") -> ValidationReport`.
2. THE API SHALL expose a `load_policy` function that accepts a file path or MCP source identifier and returns a `Policy`.
3. THE API SHALL expose a `load_dataset` function that accepts a file path and returns a list of Records.
4. THE `validate` function SHALL call each registered Validator against the Dataset and accumulate all Findings into a `ValidationReport`.
5. THE `validate` function SHALL write JSON and Markdown reports to `output_dir` when `output_dir` is not `None`.
6. ALL public API functions SHALL include type hints on all parameters and return types.
7. THE API SHALL be importable from the top-level `policy_dq` package (e.g., `from policy_dq import validate`).

---

### Requirement 18: Round-Trip Rule Serialisation

**User Story:** As a data engineer, I want rules serialised and deserialised losslessly, so that the loaded policy is identical to what was written to the file.

#### Acceptance Criteria

1. FOR ALL valid Policy objects, serialising to JSON then deserialising SHALL produce a Policy equal to the original (round-trip property).
2. FOR ALL valid Policy objects, serialising to YAML then deserialising SHALL produce a Policy equal to the original (round-trip property).
3. THE Rule_Loader SHALL produce the same Policy regardless of whether the source file uses YAML or JSON format, given equivalent content.

---

### Requirement 19: Deterministic Output

**User Story:** As a data engineer, I want validation outputs to be deterministic, so that identical inputs always produce identical reports and my CI pipeline behaves predictably.

#### Acceptance Criteria

1. THE Validation_Report generated from the same Dataset and Policy SHALL contain the same Findings in the same order on every run.
2. THE JSON report file written from the same Validation_Report SHALL be byte-for-byte identical on every run.
3. THE Markdown report file written from the same Validation_Report SHALL be byte-for-byte identical on every run.

---

### Requirement 20: Error Handling and Observability

**User Story:** As a data engineer, I want clear error messages when inputs are invalid, so that I can diagnose and fix problems quickly.

#### Acceptance Criteria

1. WHEN any subsystem raises an exception, THE CLI SHALL catch it, print the exception message to stderr, and exit with code `2`.
2. THE API layer SHALL propagate exceptions with descriptive messages that identify the source file, rule name, or field involved.
3. THE system SHALL NOT swallow exceptions silently; every caught exception SHALL either be re-raised with additional context or surfaced to the user.
4. WHEN a rules file contains a Rule with an unrecognised `type` value, THE Rule_Loader SHALL raise a `ValueError` listing the unrecognised type and the allowed types.
