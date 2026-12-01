# Technology Stack: policy_dq

## Runtime

- **Python 3.11+** — minimum required version; use `match` statements, `tomllib`, and `Self` where appropriate. All code must be compatible with 3.11+.

## Package Management

- **uv** — the sole package manager. Use `uv run <cmd>` to execute scripts and tools. Use `uv add` to add dependencies. Do not use `pip` directly.
- Project metadata and dependencies live in `pyproject.toml` at the workspace root.
- The package is installed in editable mode via `uv pip install -e .`.

## CLI

- **Typer** — all CLI commands are defined in `src/policy_dq/cli.py` using `typer.Typer()`.
- Use `typer.Option(...)` for all named options; use positional `typer.Argument` for file paths.
- Exit codes must be raised via `typer.Exit(code)`, never `sys.exit`.
- CLI functions must contain no business logic — they only parse arguments, call the API, and handle exceptions.

## Data Models

- **Pydantic v2** — all domain models (`Severity`, `Rule`, `Policy`, `Finding`, `ValidationReport`) are `pydantic.BaseModel` subclasses.
- Use `model_validator(mode="before")` to derive computed fields (`passed`, `finding_counts`) automatically at construction time.
- Use `model_dump_json(indent=2)` with `sort_keys=True` for deterministic JSON serialisation.
- `Record` is a plain `dict[str, object]` type alias — do not make it a Pydantic model.

## Rules and Configuration

- **PyYAML** — used exclusively for YAML rule file parsing (`yaml.safe_load`). Never use `yaml.load` without a Loader.
- Rule files may be `.yaml`, `.yml`, or `.json`. The rule loader detects format from the file extension.

## MCP Integration

- **MCP Python SDK** (`mcp`) — used in `StdioTransport` to communicate with an MCP server over stdio.
- The `Transport` ABC (`mcp_client.py`) decouples the MCP client from the transport layer so tests can inject `MockTransport`.
- Never import `StdioTransport` in test files; always use `MockTransport`.

## Testing

- **pytest** — all tests live in `tests/` and are run with `uv run pytest`.
- **Hypothesis** — property-based tests use `@given` and `@settings`. Tag each property test with a comment: `# Feature: policy-dq, Property N: <description>`.
- **pytest-cov** — coverage is measured with `uv run pytest --cov=policy_dq --cov-report=term-missing`.
- **Typer CliRunner** — CLI integration tests use `from typer.testing import CliRunner`.
- Use `unittest.mock` for patching; do not add extra mocking libraries.
- Run tests in single-execution mode: `uv run pytest --tb=short -q` (no watch mode).

## Linting and Formatting

- **Ruff** — the sole linter and formatter. Configuration lives in `pyproject.toml` under `[tool.ruff]`.
- Run formatter: `uv run ruff format .`
- Run linter: `uv run ruff check .`
- Fix auto-fixable issues: `uv run ruff check --fix .`
- Target Python version in Ruff config must match the project minimum (`py311`).

## Type Hints

- Every function and method must have complete type annotations on all parameters and the return type.
- Use `from __future__ import annotations` at the top of files where forward references are needed.
- Use `str | Path` unions for file path parameters; resolve to `Path` at the first line of the function body.
