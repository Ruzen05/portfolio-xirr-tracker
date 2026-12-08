# portfolio-xirr-tracker

[![CI](https://github.com/Ruzen05/portfolio-xirr-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/Ruzen05/portfolio-xirr-tracker/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

An investment portfolio tracker that computes true annualized **XIRR** (Extended Internal Rate of Return) across irregular SIP investments, lumpsum purchases, partial sells, and dividends using a Newton-Raphson solver with bracketed bisection fallback, backed by SQLite, FastAPI SVG charts, and a Typer/Rich CLI.

## Architecture

```mermaid
flowchart LR
    Tx["BUY / SELL / DIVIDEND Ledger + CSV Import"] --> SQLite["SQLite Cashflows & Market Prices"]
    SQLite --> Eval["Portfolio Cost-Basis & Market Valuation"]
    Eval --> Solver["Numerical XIRR Solver (Newton-Raphson + Bisection)"]
    Solver --> UI["FastAPI Dashboard (SVG Chart) & Rich CLI"]
```

## Quickstart

```bash
uv sync --dev

# Seed demo SIP/lumpsum/dividend transactions and compute XIRR
uv run xirr-track seed-demo

# Launch web dashboard on http://127.0.0.1:8000
uv run xirr-track serve
```

## Running Tests

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```
