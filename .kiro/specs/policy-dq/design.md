# Design Document

## Overview

policy-dq is a Policy-Driven Data Quality Validator written in Python 3.11+. It reads structured datasets (CSV or JSON), loads validation rules (from local YAML/JSON files or an MCP server), runs every rule against every record, and produces a structured `ValidationReport`. The report is emitted as a console summary, a JSON file, and a Markdown file. The CLI exits with code 0 when all findings are below the configured severity threshold, 1 when findings at or above the threshold exist, and 2 for any input or configuration error.

The system is designed to be:

- **Modular**: each subsystem (parsers, validators, rule loader, MCP client, reporters, CLI, models) is a separate Python module with a clear interface.
- **Testable**: business logic is in pure or near-pure functions; the CLI delegates entirely to the API layer; the MCP client accepts an injectable transport.
- **Deterministic**: given identical inputs, every output — in-memory report, JSON file, Markdown file — is identical.
- **Importable as a library**: the full pipeline is accessible through a first-class Python API without invoking the CLI.

---

## Architecture

The system is organised as a single installable package (`policy_dq`) with a flat module structure under `src/policy_dq/`.

```
src/policy_dq/
├── __init__.py          # Re-exports public API: validate, load_policy, load_dataset
├── models.py            # Pydantic v2 models: Severity, Rule, Policy, Finding, ValidationReport, Record
├── parsers.py           # CSV and JSON parsers
├── rule_loader.py       # Local YAML/JSON rule loading and schema validation
├── mcp_client.py        # MCP client with pluggable transport
├── validators/
│   ├── __init__.py      # dispatch table: rule_type → validator function
│   ├── required.py
│   ├── type_check.py
│   ├── regex_check.py
│   ├── range_check.py
│   ├── uniqueness.py
│   └── cross_field.py
├── reporters/
│   ├── __init__.py
│   ├── console.py
│   ├── json_reporter.py
│   └── markdown_reporter.py
├── api.py               # validate(), load_policy(), load_dataset() — no CLI imports
└── cli.py               # Typer app with validate and summarize commands
```

```mermaid
flowchart TD
    CLI["CLI (cli.py)\ntyper.Typer"] -->|calls| API["API (api.py)\nvalidate()"]
    API --> Parser["Parsers (parsers.py)\nparse_csv / parse_json"]
    API --> RuleLoader["Rule Loader (rule_loader.py)\nload_policy"]
    API --> Validators["Validators (validators/)"]
    API --> Reporters["Reporters (reporters/)"]
    RuleLoader -->|local file| FS["YAML / JSON file"]
    RuleLoader -->|MCP source| MCP["MCP Client (mcp_client.py)"]
    MCP --> Transport["Transport (pluggable)\nStdioTransport | MockTransport"]
    Validators --> Models["Models (models.py)\nFinding, ValidationReport"]
    Reporters --> Models
```

Data flows in one direction: CLI → API → (Parser + RuleLoader) → Validators → Reporters. No module below the API layer imports from the CLI.

---

## Components and Interfaces

### Models (`models.py`)

```python
from enum import Enum
from pydantic import BaseModel, model_validator


class Severity(str, Enum):
    info = "info"
    warning = "warning"
    error = "error"


SEVERITY_ORDER = [Severity.error, Severity.warning, Severity.info]


class Rule(BaseModel):
    name: str
    field: str | None = None
    type: (
        str  # "required" | "type_check" | "regex" | "range" | "unique" | "cross_field"
    )
    params: dict = {}
    severity: Severity = Severity.warning


class Policy(BaseModel):
    name: str
    rules: list[Rule]


# Record is a plain type alias — no Pydantic overhead at the record level
Record = dict[str, object]


class Finding(BaseModel):
    rule_name: str
    field: str | None
    record_index: int | None
    message: str
    severity: Severity


class ValidationReport(BaseModel):
    dataset_path: str
    policy_name: str
    total_records: int
    findings: list[Finding]
    finding_counts: dict[Severity, int]
    passed: bool

    @model_validator(mode="before")
    @classmethod
    def _derive_fields(cls, data):
        findings = data.get("findings", [])
        data["passed"] = len(findings) == 0
        data["finding_counts"] = {
            s: sum(
                1
                for f in findings
                if f.get("severity") == s
                or (hasattr(f, "severity") and f.severity == s)
            )
            for s in Severity
        }
        return data
```

`Record` is intentionally a plain `dict` alias rather than a Pydantic model because records are intermediate data whose schema is unknown at import time.

### Parsers (`parsers.py`)

Two public functions, no shared state:

```python
def parse_csv(path: str | Path) -> list[Record]: ...
def parse_json(path: str | Path) -> list[Record]: ...
```

**CSV parser**: uses `csv.DictReader` with `encoding="utf-8-sig"` (which strips BOM automatically). Raises `FileNotFoundError` if the file is absent; raises `ValueError` on `csv.Error`.

**JSON parser**: reads the file, calls `json.loads`. If the top-level value is a `dict`, wraps it in a list. If it is a `list`, validates each element is a `dict`; if not, raises `ValueError`. Raises `FileNotFoundError` on absent file, `ValueError` on bad JSON or invalid structure.

**Dispatch** in `api.py` selects the parser based on the file extension (`.csv` → `parse_csv`, `.json` → `parse_json`).

### Rule Loader (`rule_loader.py`)

```python
def load_policy(source: str | Path) -> Policy: ...
```

Reads the file (supports `.yaml`, `.yml`, `.json`). The raw dict is passed through Pydantic's `Policy.model_validate()`; any schema error surfaces as `ValueError` with the rule name and the validation error. Raises `FileNotFoundError` for absent files, `ValueError` for parse errors or unknown rule types.

Unknown `type` values are caught during Pydantic validation by a `field_validator` on `Rule.type` that checks membership in the allowed set and raises `ValueError` listing the value and the allowed types.

Severity defaults to `warning` via the Pydantic field default.

### MCP Client (`mcp_client.py`)

The MCP client uses a **protocol/transport split** to remain testable without a live server. A `Transport` abstract base class defines the contract; concrete implementations are `StdioTransport` (wraps the `mcp` SDK) and `MockTransport` (accepts canned responses in tests).

```python
from abc import ABC, abstractmethod


class Transport(ABC):
    @abstractmethod
    def call_tool(self, tool_name: str, arguments: dict) -> dict: ...


class StdioTransport(Transport):
    """Wraps the mcp Python SDK subprocess/stdio transport."""

    def __init__(self, server_command: list[str]): ...
    def call_tool(self, tool_name: str, arguments: dict) -> dict: ...


class MockTransport(Transport):
    """Returns pre-configured responses. Used in tests."""

    def __init__(self, responses: dict[str, dict]): ...
    def call_tool(self, tool_name: str, arguments: dict) -> dict: ...


class MCPClient:
    def __init__(self, transport: Transport): ...
    def fetch_policy(self, source_id: str) -> Policy: ...
```

`fetch_policy` sends a `call_tool("get_policy", {"id": source_id})` request via the transport, deserialises the response with `Policy.model_validate()`, applies the same schema validation as `Rule_Loader`, and raises `ConnectionError` / `RuntimeError` for transport-layer failures.

### Validators (`validators/`)

Each validator is a module-level function following this signature:

```python
# Record-level validators (required, type_check, regex, range, cross_field)
def validate(record: Record, record_index: int, rule: Rule) -> list[Finding]: ...


# Dataset-level validators (uniqueness — needs all records)
def validate(records: list[Record], rule: Rule) -> list[Finding]: ...
```

The dispatch table in `validators/__init__.py` maps rule types to functions:

```python
VALIDATORS: dict[str, Callable] = {
    "required": required.validate,
    "type_check": type_check.validate,
    "regex": regex_check.validate,
    "range": range_check.validate,
    "unique": uniqueness.validate,
    "cross_field": cross_field.validate,
}
```

The `api.validate()` function separates record-level rules from dataset-level rules and calls each validator accordingly.

**Validator behaviours:**

| Validator | Produces Finding when… |
|---|---|
| `required` | field absent, `None`, or empty string |
| `type_check` | value cannot be cast to the specified type (int, float, date with format, bool) |
| `regex` | `re.fullmatch(pattern, value)` returns `None`; raises `ValueError` at load time for invalid patterns |
| `range` | numeric value < `min` or > `max`; also when value cannot be parsed as a number |
| `unique` | two or more records share the same non-null field value (one Finding per duplicate beyond the first) |
| `cross_field` | expression evaluates to `False`; also when any referenced field is absent |

`cross_field` expressions are evaluated with a restricted `eval` using only the record's fields as the local namespace and an empty global namespace. The parser rejects expressions with unsupported syntax at rule-load time.

### API (`api.py`)

```python
def load_dataset(path: str | Path) -> list[Record]: ...


def load_policy(
    source: str | Path,
    transport: Transport | None = None,
) -> Policy: ...


def validate(
    dataset_path: str | Path,
    rules_source: str | Path,
    output_dir: str | Path | None = None,
    severity_threshold: str = "error",
    transport: Transport | None = None,
) -> ValidationReport: ...
```

`validate` orchestrates the full pipeline:

1. `load_dataset(dataset_path)` → `records`
2. `load_policy(rules_source, transport=transport)` → `policy`
3. Run all record-level validators, then dataset-level validators, accumulate `findings`
4. Construct `ValidationReport`
5. If `output_dir` is set, write JSON and Markdown reports
6. Return `ValidationReport`

`load_policy` checks whether the source is a file path that exists; if not, it treats it as an MCP source identifier and delegates to `MCPClient`.

### Reporters (`reporters/`)

All three reporters are pure functions (no I/O side-effects in the return value):

```python
# console.py
def render(report: ValidationReport) -> str: ...


# json_reporter.py
def write(report: ValidationReport, output_dir: Path) -> Path: ...


# markdown_reporter.py
def write(report: ValidationReport, output_dir: Path) -> Path: ...
```

**Console reporter**: formats the summary line, then groups findings by severity in the order `error → warning → info`, iterating over `SEVERITY_ORDER`. Each finding prints as `[SEVERITY] rule_name | field | record #N | message`.

**JSON reporter**: uses `report.model_dump_json(indent=2)` with `sort_keys=True` for determinism. Writes to `<output_dir>/<dataset_stem>_report.json`. Creates the output directory with `Path.mkdir(parents=True, exist_ok=True)`.

**Markdown reporter**: writes a summary table header followed by a findings table if findings exist, or a "✅ All checks passed" section otherwise. Uses an explicit string builder (not a template engine) to keep output deterministic. Writes to `<output_dir>/<dataset_stem>_report.md`.

### CLI (`cli.py`)

```python
app = typer.Typer()


@app.command()
def validate(
    input_file: Path,
    rules: str = typer.Option(...),
    output_dir: Path = typer.Option(Path(".")),
    severity_threshold: str = typer.Option("error"),
) -> None: ...


@app.command()
def summarize(report_file: Path) -> None: ...
```

Both commands wrap their body in a `try/except` that catches all exceptions, prints to `stderr`, and raises `typer.Exit(2)`. On success, `validate` raises `typer.Exit(0)` or `typer.Exit(1)` depending on whether any findings meet or exceed the threshold. No business logic lives in CLI functions.

---

## Data Models

### Rule schema (YAML example)

```yaml
name: example-policy
rules:
  - name: id_required
    field: id
    type: required
    severity: error

  - name: age_range
    field: age
    type: range
    params:
      min: 0
      max: 150
    severity: warning

  - name: email_format
    field: email
    type: regex
    params:
      pattern: "^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"
    severity: warning

  - name: end_after_start
    type: cross_field
    params:
      expression: "end_date >= start_date"
    severity: error
```

### Finding example (JSON)

```json
{
  "rule_name": "age_range",
  "field": "age",
  "record_index": 4,
  "message": "Value '200' exceeds maximum of 150",
  "severity": "warning"
}
```

### ValidationReport example (JSON)

```json
{
  "dataset_path": "data/customers.csv",
  "policy_name": "example-policy",
  "total_records": 1000,
  "findings": [...],
  "finding_counts": {"error": 2, "warning": 5, "info": 0},
  "passed": false
}
```

### Model relationships

```mermaid
classDiagram
    class Policy {
        +str name
        +list~Rule~ rules
    }
    class Rule {
        +str name
        +str|None field
        +str type
        +dict params
        +Severity severity
    }
    class ValidationReport {
        +str dataset_path
        +str policy_name
        +int total_records
        +list~Finding~ findings
        +dict finding_counts
        +bool passed
    }
    class Finding {
        +str rule_name
        +str|None field
        +int|None record_index
        +str message
        +Severity severity
    }
    class Severity {
        <<enumeration>>
        info
        warning
        error
    }
    Policy "1" --> "*" Rule
    ValidationReport "1" --> "*" Finding
    Rule --> Severity
    Finding --> Severity
```

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: CSV parsing preserves structure

*For any* CSV text with N data rows and K header columns, parsing it produces a list of exactly N Records, each with exactly K keys equal to the header names.

**Validates: Requirements 1.1**

---

### Property 2: JSON array round-trip preserves content

*For any* list of dicts with JSON-serialisable values, writing it to a JSON file and parsing it returns a list of Records equal to the original.

**Validates: Requirements 2.1**

---

### Property 3: JSON single-object wrapping

*For any* dict, writing it as a top-level JSON object and parsing it returns a list of exactly one Record equal to the original dict.

**Validates: Requirements 2.2**

---

### Property 4: Policy JSON round-trip

*For any* valid Policy object, serialising it to JSON with `model_dump_json()` and then deserialising with `Policy.model_validate(json.loads(...))` produces a Policy equal to the original.

**Validates: Requirements 18.1**

---

### Property 5: Policy YAML round-trip

*For any* valid Policy object, serialising it to YAML with `yaml.dump(policy.model_dump(mode="json"))` and then loading it with `Rule_Loader.load_policy()` produces a Policy equal to the original.

**Validates: Requirements 18.2**

---

### Property 6: Format equivalence

*For any* valid Policy, loading it from its JSON representation and loading it from its YAML representation produce equal Policy objects.

**Validates: Requirements 18.3**

---

### Property 7: Severity default

*For any* Rule dict that omits the `severity` field, loading it via the Rule_Loader produces a Rule with `severity == Severity.warning`.

**Validates: Requirements 3.6**

---

### Property 8: Required validator — missing or empty triggers Finding

*For any* Record and `required` Rule where the targeted field is absent, `None`, or an empty string, the required validator produces exactly one Finding.

**Validates: Requirements 5.1, 5.2**

---

### Property 9: Required validator — non-empty produces no Finding

*For any* Record and `required` Rule where the targeted field holds a non-empty, non-None value, the required validator produces no Findings.

**Validates: Requirements 5.3**

---

### Property 10: Type check validator correctness

*For any* `type_check` Rule with type `integer`, `float`, `date`, or `boolean`, and any Record field value: the validator produces a Finding if and only if the value cannot be parsed as the specified type (using the same parsing logic as the validator implementation).

**Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.5**

---

### Property 11: Regex validator correctness

*For any* valid regex pattern and any string value: the regex validator produces a Finding if and only if `re.fullmatch(pattern, value)` returns `None`.

**Validates: Requirements 7.1, 7.2**

---

### Property 12: Range validator correctness

*For any* `range` Rule with optional `min` and `max`, and any Record with a parseable numeric field value: the validator produces a Finding if and only if the value is strictly less than `min` (when set) or strictly greater than `max` (when set). Values within `[min, max]` produce no Finding.

**Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5**

---

### Property 13: Uniqueness validator Finding count

*For any* list of Records where a field has D duplicate values beyond the first occurrence (null/empty values excluded), the uniqueness validator produces exactly D Findings.

**Validates: Requirements 9.1, 9.2, 9.3**

---

### Property 14: Cross-field validator correctness

*For any* Record with all expression fields present and any supported comparison expression: the cross-field validator produces a Finding if and only if the expression evaluates to `False` over the record's field values.

**Validates: Requirements 10.1, 10.2, 10.4**

---

### Property 15: ValidationReport invariants

*For any* list of Findings, constructing a `ValidationReport` produces a report where `passed == (len(findings) == 0)` and `finding_counts[s] == sum(1 for f in findings if f.severity == s)` for every Severity `s`.

**Validates: Requirements 11.3, 11.4**

---

### Property 16: JSON reporter determinism

*For any* `ValidationReport`, calling the JSON reporter twice on the same report produces byte-for-byte identical output both times.

**Validates: Requirements 13.4, 19.2**

---

### Property 17: Markdown reporter determinism

*For any* `ValidationReport`, calling the Markdown reporter twice on the same report produces byte-for-byte identical output both times.

**Validates: Requirements 14.5, 19.3**

---

### Property 18: Validation determinism

*For any* dataset and policy, calling `api.validate()` twice with the same inputs produces identical `ValidationReport` objects (same findings in the same order).

**Validates: Requirements 19.1**

---

### Property 19: Console reporter contains required fields

*For any* `ValidationReport` with at least one Finding, the console reporter output contains the dataset path, total record count, total finding count, and each Finding's severity, rule name, field, record index, and message.

**Validates: Requirements 12.1, 12.2**

---

### Property 20: Unrecognised rule type raises ValueError

*For any* rule dict with a `type` value not in the set `{"required", "type_check", "regex", "range", "unique", "cross_field"}`, loading it via the Rule_Loader raises a `ValueError` whose message contains the unrecognised type string and lists the allowed types.

**Validates: Requirements 20.4, 3.3**

---

## Error Handling

All error handling follows a consistent pattern: each subsystem raises a typed Python exception with a descriptive message; the CLI catches all exceptions at the top level and maps them to exit code 2.

| Situation | Exception raised | Raised by |
|---|---|---|
| Input file not found | `FileNotFoundError` with file path | Parsers, Rule_Loader |
| Malformed CSV | `ValueError` with description | CSV parser |
| Malformed or invalid-structure JSON | `ValueError` with description | JSON parser |
| Rules file not found | `FileNotFoundError` with file path | Rule_Loader |
| Invalid YAML/JSON syntax in rules | `ValueError` with description | Rule_Loader |
| Rule fails schema validation | `ValueError` with rule name and error | Rule_Loader, MCP_Client |
| Unrecognised rule `type` | `ValueError` listing value and allowed set | Rule_Loader |
| Invalid regex pattern | `ValueError` with pattern and regex error | Rule_Loader (at load time) |
| Invalid cross-field expression | `ValueError` with expression | Rule_Loader (at load time) |
| MCP server unreachable | `ConnectionError` with server address | MCP_Client |
| MCP server error response | `RuntimeError` with server message | MCP_Client |
| Report file write failure | `IOError` with target path | Reporters |

Errors are never swallowed silently. The API layer re-raises all exceptions with additional context (source path, rule name, field) when available.

The CLI top-level error handler:

```python
try:
    report = api.validate(...)
except Exception as exc:
    typer.echo(str(exc), err=True)
    raise typer.Exit(2)
```

---

## Testing Strategy

### Framework and tools

- **pytest** for all tests
- **[Hypothesis](https://hypothesis.readthedocs.io/)** for property-based tests (minimum 100 iterations per property by default; configure with `@settings(max_examples=200)` for critical properties)
- **pytest-cov** for coverage
- **Typer's `CliRunner`** for CLI integration tests
- **`unittest.mock`** for transport injection in MCP tests

### Test layout

```
tests/
├── conftest.py                  # shared fixtures: tmp_dir, sample_policy, sample_records
├── test_models.py               # unit + property tests for models (Properties 15)
├── test_parsers.py              # unit + property tests for parsers (Properties 1–3)
├── test_rule_loader.py          # unit + property tests for rule loader (Properties 4–7, 20)
├── test_mcp_client.py           # unit tests with MockTransport (Req 4)
├── validators/
│   ├── test_required.py         # Properties 8–9
│   ├── test_type_check.py       # Property 10
│   ├── test_regex.py            # Property 11
│   ├── test_range.py            # Property 12
│   ├── test_uniqueness.py       # Property 13
│   └── test_cross_field.py      # Property 14
├── reporters/
│   ├── test_console.py          # Property 19
│   ├── test_json_reporter.py    # Property 16
│   └── test_markdown_reporter.py # Property 17
├── test_api.py                  # Property 18; API contract smoke tests
└── test_cli.py                  # Typer CliRunner integration tests (Req 15, 16)
```

### Property-based test structure

Each property test follows this pattern:

```python
from hypothesis import given, settings
from hypothesis import strategies as st


@given(
    records=st.lists(st.dictionaries(st.text(min_size=1), st.text()), min_size=1),
)
@settings(max_examples=200)
def test_csv_parsing_preserves_structure(tmp_path, records):
    # Feature: policy-dq, Property 1: CSV parsing preserves structure
    ...
```

The tag comment (`# Feature: policy-dq, Property N: ...`) links each test back to the design property.

### Unit test balance

Unit tests cover:

- Specific parser examples (BOM stripping, empty file, header-only, malformed CSV)
- Known rule validation errors (missing required field, type mismatch examples)
- Error paths (FileNotFoundError, ValueError, ConnectionError)
- CLI exit codes via CliRunner with prepared fixture files

Property tests cover all universal invariants listed in the Correctness Properties section.

Avoid duplicating coverage: if a property test already exercises a path exhaustively, an example-based test is not needed for the same path.

### MCP testing

`MockTransport` enables all four MCP client behaviours to be tested without a live server:

```python
def test_fetch_policy_success():
    transport = MockTransport({"get_policy": {"name": "p", "rules": [...]}})
    client = MCPClient(transport=transport)
    policy = client.fetch_policy("my-policy")
    assert policy.name == "p"


def test_fetch_policy_unreachable():
    transport = MockTransport({"get_policy": ConnectionError("refused")})
    client = MCPClient(transport=transport)
    with pytest.raises(ConnectionError):
        client.fetch_policy("my-policy")
```

### Running tests

```bash
# Single run (no watch mode)
uv run pytest --tb=short -q

# With coverage
uv run pytest --cov=policy_dq --cov-report=term-missing

# Property tests only
uv run pytest -k "property or round_trip" --tb=short
```
