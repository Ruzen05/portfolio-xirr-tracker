"""Typer + Rich CLI for tracking investments and computing true XIRR."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from portfolio_xirr_tracker.config import PortfolioConfig
from portfolio_xirr_tracker.models import Transaction, TxType
from portfolio_xirr_tracker.services.portfolio import (
    evaluate_portfolio,
    import_transactions_csv,
    seed_demo_portfolio,
)
from portfolio_xirr_tracker.services.storage import PortfolioStorage
from portfolio_xirr_tracker.web import create_web_app

app = typer.Typer(
    name="xirr-track",
    help="Track uneven investments and compute true annualized XIRR returns.",
    no_args_is_help=True,
)
console = Console()


def _storage(db_path: Path | None) -> PortfolioStorage:
    cfg = PortfolioConfig.from_env()
    return PortfolioStorage(db_path or cfg.db_path)


@app.command("seed-demo")
def seed_demo(db_path: Annotated[Path | None, typer.Option()] = None) -> None:
    """Seed uneven multi-date SIP, partial sell, and dividend portfolio."""
    st = _storage(db_path)
    as_of = seed_demo_portfolio(st)
    snap = evaluate_portfolio(st, as_of=as_of)
    console.print(
        f"[green]Demo seeded.[/green] Portfolio Value=${snap.total_market_value:,.2f} | "
        f"XIRR=[bold cyan]{snap.portfolio_xirr_pct:+.2f}%[/bold cyan]"
    )


@app.command("add-tx")
def add_tx(
    ticker: Annotated[str, typer.Argument()],
    tx_type: Annotated[TxType, typer.Argument()],
    tx_date: Annotated[str, typer.Argument(help="YYYY-MM-DD")],
    units: Annotated[float, typer.Option()] = 0.0,
    price: Annotated[float, typer.Option()] = 0.0,
    amount: Annotated[float | None, typer.Option()] = None,
    db_path: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Add a BUY, SELL, or DIVIDEND transaction."""
    st = _storage(db_path)
    saved = st.add_transaction(
        Transaction(
            ticker=ticker,
            tx_type=tx_type,
            tx_date=date.fromisoformat(tx_date),
            units=units,
            price=price,
            amount=amount,
        )
    )
    console.print(f"[green]Recorded {saved.tx_type}[/green] #{saved.id} for {saved.ticker}")


@app.command("import-csv")
def import_csv(
    csv_file: Annotated[Path, typer.Argument()],
    db_path: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Bulk import transactions from CSV (`ticker,tx_type,tx_date,units,price,amount`)."""
    st = _storage(db_path)
    n = import_transactions_csv(st, csv_file)
    console.print(f"[green]Imported {n} transactions[/green] from {csv_file}")


@app.command()
def summary(
    as_of: Annotated[str | None, typer.Option("--as-of")] = None,
    db_path: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Display portfolio holdings, market valuation, and annualized XIRR."""
    st = _storage(db_path)
    eval_date = date.fromisoformat(as_of) if as_of else None
    snap = evaluate_portfolio(st, as_of=eval_date)
    table = Table(title=f"Portfolio Summary (as of {snap.as_of})")
    table.add_column("Ticker", style="cyan")
    table.add_column("Units", justify="right")
    table.add_column("Avg Cost", justify="right")
    table.add_column("Value", justify="right", style="green")
    table.add_column("XIRR", justify="right", style="magenta")
    for h in snap.holdings:
        x_s = f"{h.xirr_pct:+.2f}%" if h.xirr_pct is not None else "-"
        table.add_row(
            h.ticker,
            f"{h.units_held:g}",
            f"${h.avg_cost:,.2f}",
            f"${h.market_value:,.2f}",
            x_s,
        )
    console.print(table)
    console.print(
        f"Net Invested: ${snap.total_invested_net:,.2f} | "
        f"Value: ${snap.total_market_value:,.2f} | "
        f"Portfolio XIRR: {snap.portfolio_xirr_pct}%"
    )


@app.command()
def serve(
    host: Annotated[str, typer.Option()] = "127.0.0.1",
    port: Annotated[int, typer.Option()] = 8000,
) -> None:
    """Start the FastAPI Portfolio XIRR Tracker web dashboard."""
    uvicorn.run(create_web_app(), host=host, port=port)
