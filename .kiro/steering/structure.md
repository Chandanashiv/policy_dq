# Project Structure: policy_dq

## Folder Layout

```
policy_dq/                        # workspace root
├── pyproject.toml                 # project metadata, dependencies, tool config
├── README.md
├── .python-version                # pins the Python version for uv
├── src/
│   └── policy_dq/                # installable package
│       ├── __init__.py            # re-exports public API: validate, load_policy, load_dataset
│       ├── models.py              # Pydantic models: Severity, Rule, Policy, Finding, ValidationReport
│       ├── parsers.py             # parse_csv, parse_json
│       ├── rule_loader.py         # load_policy (local YAML/JSON)
│       ├── mcp_client.py          # Transport ABC, StdioTransport, MockTransport, MCPClient
│       ├── api.py                 # validate(), load_policy(), load_dataset() — no CLI imports
│       ├── cli.py                 # Typer app: validate and summarize commands
│       ├── validators/
│       │   ├── __init__.py        # VALIDATORS dispatch table
│       │   ├── required.py
│       │   ├── type_check.py
│       │   ├── regex_check.py
│       │   ├── range_check.py
│       │   ├── uniqueness.py
│       │   └── cross_field.py
│       └── reporters/
│           ├── __init__.py
│           ├── console.py
│           ├── json_reporter.py
│           └── markdown_reporter.py
└── tests/
    ├── conftest.py                # shared fixtures: tmp_path helpers, sample_policy, sample_records
    ├── test_models.py
    ├── test_parsers.py
    ├── test_rule_loader.py
    ├── test_mcp_client.py
    ├── test_api.py
    ├── test_cli.py
    ├── validators/
    │   ├── test_required.py
    │   ├── test_type_check.py
    │   ├── test_regex.py
    │   ├── test_range.py
    │   ├── test_uniqueness.py
    │   └── test_cross_field.py
    └── reporters/
        ├── test_console.py
        ├── test_json_reporter.py
        └── test_markdown_reporter.py
```

## Module Boundaries

| Module | Responsibility | Must NOT import from |
|---|---|---|
| `models.py` | Domain types only | Any other policy_dq module |
| `parsers.py` | File I/O, returns `list[Record]` | validators, reporters, cli |
| `rule_loader.py` | YAML/JSON → Policy | parsers, validators, reporters, cli, mcp_client |
| `mcp_client.py` | MCP transport, returns Policy | parsers, validators, reporters, cli |
| `validators/` | Pure validation logic, returns `list[Finding]` | parsers, reporters, cli, api |
| `reporters/` | Serialise ValidationReport to string/file | parsers, validators, cli, api |
| `api.py` | Orchestrates the full pipeline | cli |
| `cli.py` | Argument parsing, calls api, handles exit codes | validators, reporters (direct) |

Data flows in one direction: `cli → api → (parsers + rule_loader/mcp_client) → validators → reporters`.

## Naming Conventions

- **Modules**: `snake_case` (e.g., `rule_loader.py`, `json_reporter.py`).
- **Classes**: `PascalCase` (e.g., `ValidationReport`, `MockTransport`).
- **Functions and variables**: `snake_case` (e.g., `parse_csv`, `load_policy`).
- **Constants**: `UPPER_SNAKE_CASE` (e.g., `VALIDATORS`, `SEVERITY_ORDER`).
- **Type aliases**: `PascalCase` (e.g., `Record`).
- **Private helpers**: prefix with a single underscore (e.g., `_derive_fields`).
- Rule `type` values in YAML/JSON are lowercase strings: `required`, `type_check`, `regex`, `range`, `unique`, `cross_field`.
- Report output files follow the pattern `<dataset_stem>_report.json` and `<dataset_stem>_report.md`.

## Test Layout and Expectations

- Every source module under `src/policy_dq/` has a corresponding test file (or sub-package) under `tests/`.
- Test files mirror the source structure: `validators/test_required.py` tests `validators/required.py`.
- `conftest.py` at the top of `tests/` provides shared fixtures; sub-packages do not duplicate them.
- Property-based tests use Hypothesis and are tagged with `# Feature: policy-dq, Property N: <description>` immediately above the test function.
- Example-based tests cover specific edge cases (BOM stripping, empty file, malformed input, error paths).
- Do not duplicate coverage: if a property test exhaustively covers a path, skip a redundant example test for the same path.
- All tests must pass with `uv run pytest --tb=short -q` before any PR is merged.
