# Quality Standards: policy_dq

## Clean Architecture and Separation of Concerns

- Each module has exactly one responsibility. Do not let concerns leak across module boundaries (see `structure.md` for the boundary table).
- The `api.py` module is the sole orchestrator. No other module coordinates multiple subsystems.
- No module below `api.py` may import from `cli.py`. The dependency arrow always points downward: `cli → api → subsystems`.

## Business Logic Must Not Live in CLI Functions

- CLI command functions (`validate`, `summarize`) may only: parse Typer arguments, call an `api.*` function, catch exceptions, print output, and raise `typer.Exit(code)`.
- Any conditional logic, data transformation, looping, or decision-making belongs in `api.py` or the relevant subsystem module.
- If you find yourself writing an `if` or `for` inside a CLI function that is not related to argument handling or error reporting, move it to the API layer.

## Deterministic Validation Findings and Reports

- The order of Findings in `ValidationReport.findings` must be stable across runs: iterate records in index order, rules in policy order.
- JSON reports must use `model_dump_json(indent=2)` with `sort_keys=True`. Never use `json.dumps` with default key ordering on a dict.
- Markdown reports must use an explicit string builder, not a template engine, to guarantee identical output.
- Avoid any source of non-determinism: do not use `set` iteration, `dict` insertion order from dynamic sources, or random seeds.

## Meaningful Automated Tests

- Every public function must have at least one test.
- Error paths (FileNotFoundError, ValueError, ConnectionError) must be tested explicitly — do not assume happy-path coverage is sufficient.
- Property-based tests (Hypothesis) must be used for all 20 correctness properties defined in `design.md`. Tag each with `# Feature: policy-dq, Property N:`.
- MCP tests must use `MockTransport`; they must never require a live MCP server.
- CLI tests must use Typer's `CliRunner` and verify both stdout/stderr content and exit codes.
- Minimum meaningful coverage target: every module in `src/policy_dq/` should have branch coverage above 80%.

## Error Handling

- Every subsystem raises typed exceptions with descriptive messages (see the error table in `design.md`).
- Never swallow an exception silently with a bare `except: pass`.
- When re-raising, add context: include the file path, rule name, or field name so the caller knows where the error originated.
- The CLI top-level handler catches all exceptions, prints to `stderr`, and exits with code `2`. It does not print tracebacks to stdout.
- Use `FileNotFoundError` for absent files, `ValueError` for schema/parse errors, `ConnectionError` for unreachable MCP servers, `RuntimeError` for MCP server-side errors, and `IOError` for report write failures.

## Type Hints

- Every function signature must include type annotations on all parameters and the return type — no bare `Any` unless unavoidable.
- Use `str | Path` for file path parameters; resolve to `pathlib.Path` at the start of the function body.
- Use `from __future__ import annotations` at the top of files with forward references.
- Run `uv run ruff check .` and ensure zero type-related lint errors before committing.

## Avoid Unnecessary Complexity

- Prefer a plain function over a class when there is no state to encapsulate.
- Prefer `csv.DictReader` over a custom CSV parser; prefer `json.loads` over a streaming JSON parser.
- Do not add dependencies that are not listed in the tech stack. If a new library seems necessary, discuss it first.
- Do not add abstraction layers, registries, or plugin systems beyond what the design specifies.
- Keep the `cross_field` expression evaluator simple: a restricted `eval` with an empty global namespace and the record fields as locals. Do not build a custom expression parser.
- If a proposed change increases complexity without a clear benefit stated in the requirements or design, it should not be merged.
