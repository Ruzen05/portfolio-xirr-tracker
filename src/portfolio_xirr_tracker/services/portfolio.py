"""Portfolio aggregation, per-asset XIRR, CSV loader, demo seeder, & SVG bar chart."""

from __future__ import annotations

import csv
import html
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path

from portfolio_xirr_tracker.models import HoldingSummary, PortfolioSummary, Transaction
from portfolio_xirr_tracker.services.storage import PortfolioStorage
from portfolio_xirr_tracker.services.xirr import compute_xirr


def evaluate_portfolio(
    storage: PortfolioStorage,
    as_of: date | None = None,
) -> PortfolioSummary:
    """Calculate holdings cost basis, valuation, unrealized gains, and XIRR returns."""
    eval_date = as_of or datetime.now(UTC).date()
    txs = storage.list_transactions()
    prices = storage.get_prices()

    by_ticker: dict[str, list[Transaction]] = defaultdict(list)
    for tx in txs:
        by_ticker[tx.ticker].append(tx)

    portfolio_cashflows: list[tuple[date, float]] = []
    holdings: list[HoldingSummary] = []
    total_invested_net = 0.0
    total_market_value = 0.0

    for ticker, t_list in sorted(by_ticker.items()):
        units = 0.0
        cost_pool = 0.0
        net_cash_out = 0.0
        last_price = 0.0
        asset_flows: list[tuple[date, float]] = []

        for tx in t_list:
            amt = tx.resolved_amount()
            if tx.tx_type == "BUY":
                units += tx.units
                cost_pool += amt
                net_cash_out += amt
                last_price = tx.price
                cf = (tx.tx_date, -amt)
                asset_flows.append(cf)
                portfolio_cashflows.append(cf)
            elif tx.tx_type == "SELL":
                if units > 0:
                    sold_frac = min(1.0, tx.units / units)
                    cost_pool *= 1.0 - sold_frac
                units = max(0.0, units - tx.units)
                net_cash_out -= amt
                last_price = tx.price
                cf = (tx.tx_date, amt)
                asset_flows.append(cf)
                portfolio_cashflows.append(cf)
            elif tx.tx_type == "DIVIDEND":
                net_cash_out -= amt
                cf = (tx.tx_date, amt)
                asset_flows.append(cf)
                portfolio_cashflows.append(cf)

        cur_price = prices.get(ticker, last_price)
        mkt_val = round(units * cur_price, 2)
        if mkt_val > 0:
            asset_flows.append((eval_date, mkt_val))
            portfolio_cashflows.append((eval_date, mkt_val))

        avg_cost = round(cost_pool / units, 2) if units > 1e-9 else 0.0
        unrealized = round(mkt_val - cost_pool, 2)
        asset_xirr = compute_xirr(asset_flows)

        total_invested_net += net_cash_out
        total_market_value += mkt_val
        holdings.append(
            HoldingSummary(
                ticker=ticker,
                units_held=round(units, 4),
                avg_cost=avg_cost,
                current_price=round(cur_price, 2),
                invested_net=round(net_cash_out, 2),
                market_value=mkt_val,
                unrealized_gain=unrealized,
                xirr_pct=round(asset_xirr * 100.0, 2) if asset_xirr is not None else None,
            )
        )

    port_xirr = compute_xirr(portfolio_cashflows)
    net_gain = round(total_market_value - total_invested_net, 2)
    abs_pct = round((net_gain / total_invested_net) * 100.0, 2) if total_invested_net > 0 else 0.0

    return PortfolioSummary(
        as_of=eval_date,
        total_invested_net=round(total_invested_net, 2),
        total_market_value=round(total_market_value, 2),
        net_gain=net_gain,
        absolute_return_pct=abs_pct,
        portfolio_xirr_pct=round(port_xirr * 100.0, 2) if port_xirr is not None else None,
        holdings=holdings,
    )


def import_transactions_csv(storage: PortfolioStorage, csv_path: Path) -> int:
    """Import transactions (`ticker,tx_type,tx_date,units,price,amount`) from CSV."""
    count = 0
    with csv_path.open("r", newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            tx = Transaction(
                ticker=row["ticker"],
                tx_type=row["tx_type"].strip().upper(),  # type: ignore[arg-type]
                tx_date=date.fromisoformat(row["tx_date"].strip()),
                units=float(row.get("units") or 0.0),
                price=float(row.get("price") or 0.0),
                amount=float(row["amount"]) if row.get("amount") else None,
                note=row.get("note", ""),
            )
            storage.add_transaction(tx)
            count += 1
    return count


def seed_demo_portfolio(storage: PortfolioStorage) -> date:
    """Populate uneven multi-date SIP, partial sell, & dividend portfolio."""
    if not storage.list_transactions():
        sample_txs = [
            Transaction(
                ticker="VOO",
                tx_type="BUY",
                tx_date=date(2025, 1, 15),
                units=5.0,
                price=440.0,
                note="Initial lumpsum",
            ),
            Transaction(
                ticker="VOO",
                tx_type="BUY",
                tx_date=date(2025, 6, 15),
                units=3.0,
                price=470.0,
                note="Mid-year top-up",
            ),
            Transaction(
                ticker="VOO",
                tx_type="DIVIDEND",
                tx_date=date(2025, 12, 20),
                units=0.0,
                price=0.0,
                amount=65.0,
            ),
            Transaction(
                ticker="AAPL",
                tx_type="BUY",
                tx_date=date(2025, 3, 10),
                units=10.0,
                price=185.0,
            ),
            Transaction(
                ticker="AAPL",
                tx_type="SELL",
                tx_date=date(2025, 11, 5),
                units=4.0,
                price=220.0,
            ),
        ]
        for tx in sample_txs:
            storage.add_transaction(tx)
        storage.set_price("VOO", 525.0)
        storage.set_price("AAPL", 232.0)
    return date(2026, 3, 1)


def render_allocation_svg(summary: PortfolioSummary) -> str:
    """Render an inline SVG chart comparing market value & XIRR per holding."""
    width = 640
    row_h = 34
    height = 28 + max(len(summary.holdings), 1) * row_h + 12
    max_val = max((h.market_value for h in summary.holdings), default=1.0) or 1.0
    bars: list[str] = []
    for idx, h in enumerate(summary.holdings):
        y = 28 + idx * row_h
        bw = (h.market_value / max_val) * 340
        xirr_s = f"{h.xirr_pct:+.2f}% XIRR" if h.xirr_pct is not None else "N/A"
        bars.append(
            f'<text x="12" y="{y + 16}" font-size="12" fill="#e2e8f0">'
            f"{html.escape(h.ticker)}</text>"
            f'<rect x="110" y="{y + 4}" width="{bw:.1f}" height="16" rx="4" fill="#22c55e" />'
            f'<text x="{118 + bw:.1f}" y="{y + 16}" font-size="11" fill="#94a3b8">'
            f"${h.market_value:,.2f} ({xirr_s})</text>"
        )
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" '
        'style="background:#020617;border-radius:8px">'
        '<text x="12" y="18" font-size="13" font-weight="600" fill="#f8fafc">'
        "Holdings Valuation & Annualized XIRR</text>" + "".join(bars) + "</svg>"
    )
