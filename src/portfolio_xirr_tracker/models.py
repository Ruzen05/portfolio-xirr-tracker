"""Pydantic domain models for investment cashflows, holdings, and XIRR summaries."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

TxType = Literal["BUY", "SELL", "DIVIDEND"]


class Transaction(BaseModel):
    """Single investment cashflow event (buy, sell, or cash dividend)."""

    id: int | None = None
    ticker: str
    tx_type: TxType
    tx_date: date
    units: float = Field(ge=0.0)
    price: float = Field(ge=0.0)
    amount: float | None = None
    note: str = ""

    def resolved_amount(self) -> float:
        """Unsigned monetary total for this transaction."""
        if self.amount is not None:
            return round(self.amount, 2)
        return round(self.units * self.price, 2)


class HoldingSummary(BaseModel):
    """Aggregated asset position and annualized XIRR return."""

    ticker: str
    units_held: float
    avg_cost: float
    current_price: float
    invested_net: float
    market_value: float
    unrealized_gain: float
    xirr_pct: float | None = None


class PortfolioSummary(BaseModel):
    """Portfolio-level net cash invested, valuation, gain, and true XIRR."""

    as_of: date
    total_invested_net: float
    total_market_value: float
    net_gain: float
    absolute_return_pct: float
    portfolio_xirr_pct: float | None
    holdings: list[HoldingSummary]
