"""Numerical XIRR solver using Newton-Raphson with bracketed bisection fallback."""

from __future__ import annotations

from datetime import date


class XirrError(ValueError):
    """Raised when cashflows cannot yield a real internal rate of return."""


def _xnpv(rate: float, flows: list[tuple[float, float]]) -> float:
    base = 1.0 + rate
    if base <= 0.0:
        return float("inf")
    return sum(amt / (base**years) for years, amt in flows)


def _dxnpv(rate: float, flows: list[tuple[float, float]]) -> float:
    base = 1.0 + rate
    if base <= 0.0:
        return float("nan")
    return sum(-years * amt / (base ** (years + 1.0)) for years, amt in flows)


def compute_xirr(cashflows: list[tuple[date, float]], guess: float = 0.12) -> float | None:
    """Compute annualized XIRR (as decimal, e.g. `0.15` = 15%) for irregular `(date, amount)`.

    Convention: outflows (investments/buys) are negative; inflows (sells, dividends, and
    terminal current portfolio valuation) are positive. Returns None if fewer than 2
    opposite-sign cashflows exist or dates span zero days.
    """
    cleaned = [(d, float(a)) for d, a in cashflows if abs(a) > 1e-9]
    if len(cleaned) < 2:
        return None
    has_pos = any(a > 0 for _, a in cleaned)
    has_neg = any(a < 0 for _, a in cleaned)
    if not (has_pos and has_neg):
        return None

    cleaned.sort(key=lambda item: item[0])
    d0 = cleaned[0][0]
    if cleaned[-1][0] == d0:
        return None

    flows = [((d - d0).days / 365.0, amt) for d, amt in cleaned]

    # 1. Try fast Newton-Raphson iterations
    rate = guess
    for _ in range(80):
        f_val = _xnpv(rate, flows)
        if abs(f_val) < 1e-7:
            return round(rate, 6)
        df_val = _dxnpv(rate, flows)
        if df_val == 0.0 or df_val != df_val:
            break
        nxt = rate - (f_val / df_val)
        if nxt <= -0.9999 or nxt > 100.0:
            break
        if abs(nxt - rate) < 1e-9:
            return round(nxt, 6)
        rate = nxt

    # 2. Fallback: Bracketed bisection search across [-0.99, +50.0]
    low = -0.99
    high = 10.0
    f_low = _xnpv(low, flows)
    f_high = _xnpv(high, flows)
    while f_low * f_high > 0 and high < 1000.0:
        high *= 2.0
        f_high = _xnpv(high, flows)

    if f_low * f_high > 0:
        return None

    for _ in range(120):
        mid = (low + high) / 2.0
        f_mid = _xnpv(mid, flows)
        if abs(f_mid) < 1e-7 or (high - low) < 1e-9:
            return round(mid, 6)
        if f_low * f_mid <= 0:
            high = mid
            f_high = f_mid
        else:
            low = mid
            f_low = f_mid
    return round((low + high) / 2.0, 6)
