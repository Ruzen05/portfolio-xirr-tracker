# Changelog

## 0.1.0 - 2026-12-08

- Initial release of `portfolio-xirr-tracker`.
- Implemented numerical XIRR solver using Newton-Raphson with robust bisection fallback for irregular cashflows.
- Added SQLite ledger supporting BUY, SELL, and DIVIDEND events, CSV import, and per-asset + portfolio XIRR attribution.
- Added SVG asset allocation chart, Rich CLI (`xirr-track`), and FastAPI portfolio dashboard.
