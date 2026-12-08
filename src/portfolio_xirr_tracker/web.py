"""FastAPI portfolio dashboard, XIRR calculator endpoint, and transaction API."""

from __future__ import annotations

import html
from datetime import date

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from portfolio_xirr_tracker.config import PortfolioConfig
from portfolio_xirr_tracker.models import Transaction
from portfolio_xirr_tracker.services.portfolio import (
    evaluate_portfolio,
    render_allocation_svg,
    seed_demo_portfolio,
)
from portfolio_xirr_tracker.services.storage import PortfolioStorage
from portfolio_xirr_tracker.services.xirr import compute_xirr


class PriceUpdatePayload(BaseModel):
    """Market price update for a ticker."""

    ticker: str
    price: float


class AdhocXirrPayload(BaseModel):
    """Stateless cashflows payload for direct XIRR calculation."""

    cashflows: list[tuple[date, float]]


def create_web_app(
    config: PortfolioConfig | None = None,
    seed_demo: bool = True,
) -> FastAPI:
    """Create the FastAPI Portfolio XIRR Tracker application."""
    cfg = config or PortfolioConfig.from_env()
    storage = PortfolioStorage(cfg.db_path)
    demo_as_of = seed_demo_portfolio(storage) if seed_demo else None

    app = FastAPI(title="Portfolio XIRR Tracker", version="0.1.0")
    app.state.storage = storage

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> str:
        summary = evaluate_portfolio(storage, as_of=demo_as_of)
        svg = render_allocation_svg(summary)
        rows = (
            "".join(
                f"<tr><td>{html.escape(h.ticker)}</td><td>{h.units_held:g}</td>"
                f"<td>${h.avg_cost:,.2f}</td><td>${h.current_price:,.2f}</td>"
                f"<td>${h.market_value:,.2f}</td>"
                f"<td>{f'{h.xirr_pct:+.2f}%' if h.xirr_pct is not None else '-'}</td></tr>"
                for h in summary.holdings
            )
            or "<tr><td colspan='6'>No holdings recorded</td></tr>"
        )
        port_x = (
            f"{summary.portfolio_xirr_pct:+.2f}%"
            if summary.portfolio_xirr_pct is not None
            else "N/A"
        )
        return (
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<title>Portfolio XIRR Tracker</title>"
            "<style>body{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;"
            "padding:0 1rem;background:#0f172a;color:#e2e8f0}.cards{display:grid;"
            "grid-template-columns:repeat(4,1fr);gap:1rem;margin:1rem 0}.card{background:#1e293b;"
            "padding:1rem;border-radius:8px}table{width:100%;border-collapse:collapse}"
            "th,td{border:1px solid #334155;padding:.55rem;text-align:left}th{background:#1e293b}"
            "</style></head><body><h1>Portfolio XIRR Tracker</h1><div class='cards'>"
            f"<div class='card'>Net Invested<br><strong>${summary.total_invested_net:,.2f}"
            "</strong></div>"
            f"<div class='card'>Market Value<br><strong>${summary.total_market_value:,.2f}"
            "</strong></div>"
            f"<div class='card'>Net Gain<br><strong>${summary.net_gain:+,.2f}</strong></div>"
            f"<div class='card'>Portfolio XIRR<br><strong>{port_x}</strong></div></div>"
            f"{svg}<h2>Holdings</h2><table><thead><tr><th>Ticker</th><th>Units</th>"
            "<th>Avg Cost</th><th>Price</th><th>Market Value</th><th>XIRR</th></tr></thead>"
            f"<tbody>{rows}</tbody></table></body></html>"
        )

    @app.get("/api/summary")
    def api_summary(as_of: date | None = None) -> dict[str, object]:
        summary = evaluate_portfolio(storage, as_of=as_of or demo_as_of)
        return summary.model_dump(mode="json")

    @app.post("/api/transactions")
    def api_add_tx(tx: Transaction) -> dict[str, object]:
        saved = storage.add_transaction(tx)
        return saved.model_dump(mode="json")

    @app.post("/api/prices")
    def api_set_price(payload: PriceUpdatePayload) -> dict[str, object]:
        storage.set_price(payload.ticker, payload.price)
        return {"ticker": payload.ticker.upper(), "price": payload.price}

    @app.post("/api/xirr")
    def api_compute_xirr(payload: AdhocXirrPayload) -> dict[str, object]:
        val = compute_xirr(payload.cashflows)
        return {"xirr": val, "xirr_pct": round(val * 100.0, 2) if val is not None else None}

    return app
