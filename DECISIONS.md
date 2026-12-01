# Technical Decisions

This document records the key technical decisions made while developing the Policy-Driven Data Quality Validator.

## 1. Python as the Programming Language

**Decision:** Use Python 3.11 or later.

**Reason:** Python provides a strong ecosystem for data processing, validation, testing, and automation.

## 2. Pydantic for Data Models

**Decision:** Use Pydantic for defining and validating policies, rules, records, and validation reports.

**Reason:** Pydantic provides structured data validation and clear error messages.

## 3. YAML and JSON for Policy Configuration

**Decision:** Support YAML and JSON policy files.

**Reason:** These formats are readable, widely used, and easy to maintain without changing application code.

## 4. Modular Validator Architecture

**Decision:** Implement individual validators for required fields, data types, regular expressions, ranges, uniqueness, and cross-field expressions.

**Reason:** Separate validators improve maintainability, testing, and extensibility.

## 5. Configurable Severity Levels

**Decision:** Support error, warning, and info severity levels.

**Reason:** Different data quality issues have different levels of importance.

## 6. Multiple Reporting Formats

**Decision:** Generate console, JSON, and Markdown reports.

**Reason:** Console output supports interactive use, JSON supports programmatic processing, and Markdown provides human-readable documentation.

## 7. Typer for the Command-Line Interface

**Decision:** Use Typer to implement the CLI.

**Reason:** Typer provides clear command definitions, argument handling, and help output.

## 8. MCP Transport Abstraction

**Decision:** Use an abstract Transport interface with MockTransport and StdioTransport implementations.

**Reason:** This separates policy retrieval from communication details and allows testing without a live MCP server.

## 9. Automated Testing

**Decision:** Use pytest and Hypothesis.

**Reason:** Pytest supports unit and integration testing, while Hypothesis supports property-based testing across a wider range of inputs.

## 10. Ruff for Code Quality

**Decision:** Use Ruff for linting and formatting.

**Reason:** Ruff provides fast and consistent Python code-quality checks.

## 11. uv for Dependency Management

**Decision:** Use uv to manage project dependencies and execution.

**Reason:** uv provides fast dependency resolution and reproducible project environments.
