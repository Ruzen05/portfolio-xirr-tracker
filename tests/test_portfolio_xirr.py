"""Tests for XIRR math solver, uneven cashflow portfolio tracking, CSV, API, & CLI."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from portfolio_xirr_tracker.cli import app as cli_app
from portfolio_xirr_tracker.config import PortfolioConfig
from portfolio_xirr_tracker.services.portfolio import (
    evaluate_portfolio,
    import_transactions_csv,
    seed_demo_portfolio,
)
from portfolio_xirr_tracker.services.storage import PortfolioStorage
from portfolio_xirr_tracker.services.xirr import compute_xirr
from portfolio_xirr_tracker.web import create_web_app


def test_compute_xirr_matches_exact_annualized_rates() -> None:
    # Investing 1000 for exactly 1 year -> 1100 => exact 10.0% XIRR
    r1 = compute_xirr([(date(2025, 1, 1), -1000.0), (date(2026, 1, 1), 1100.0)])
    assert r1 is not None
    assert abs(r1 - 0.10) < 1e-4

    # Uneven multi-date SIP cashflows with loss (bisection/negative return check)
    r_neg = compute_xirr(
        [
            (date(2025, 1, 1), -1000.0),
            (date(2025, 7, 1), -500.0),
            (date(2026, 1, 1), 1200.0),
        ]
    )
    assert r_neg is not None and r_neg < 0.0

    # Degenerate all-positive cashflows return None
    assert compute_xirr([(date(2025, 1, 1), 100.0), (date(2026, 1, 1), 200.0)]) is None


def test_portfolio_valuation_csv_import_web_and_cli(tmp_path: Path) -> None:
    st = PortfolioStorage(tmp_path / "port.db")
    as_of = seed_demo_portfolio(st)
    snap = evaluate_portfolio(st, as_of=as_of)

    assert len(snap.holdings) == 2
    assert snap.portfolio_xirr_pct is not None and snap.portfolio_xirr_pct > 15.0
    assert snap.total_market_value > snap.total_invested_net

    csv_file = tmp_path / "trades.csv"
    csv_file.write_text(
        "ticker,tx_type,tx_date,units,price,amount,note\nMSFT,BUY,2025-02-01,2,400,,sip\n",
        encoding="utf-8",
    )
    assert import_transactions_csv(st, csv_file) == 1
    assert any(h.ticker == "MSFT" for h in evaluate_portfolio(st, as_of=as_of).holdings)

    client = TestClient(
        create_web_app(config=PortfolioConfig(db_path=tmp_path / "web.db"), seed_demo=True)
    )
    assert client.get("/").status_code == 200
    x_res = client.post(
        "/api/xirr",
        json={"cashflows": [["2025-01-01", -1000.0], ["2026-01-01", 1250.0]]},
    ).json()
    assert abs(x_res["xirr_pct"] - 25.0) < 0.1

    runner = CliRunner()
    res = runner.invoke(cli_app, ["seed-demo", "--db-path", str(tmp_path / "cli.db")])
    assert res.exit_code == 0
    assert "XIRR=" in res.output
