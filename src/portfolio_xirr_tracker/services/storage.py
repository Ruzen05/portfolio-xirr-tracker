"""SQLite storage for investment transactions and current asset market prices."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from portfolio_xirr_tracker.models import Transaction


class PortfolioStorage:
    """Persistent store for BUY/SELL/DIVIDEND cashflows and ticker valuations."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticker TEXT NOT NULL,
                    tx_type TEXT NOT NULL,
                    tx_date TEXT NOT NULL,
                    units REAL NOT NULL,
                    price REAL NOT NULL,
                    amount REAL,
                    note TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS market_prices (
                    ticker TEXT PRIMARY KEY,
                    price REAL NOT NULL
                );
                """
            )

    def add_transaction(self, tx: Transaction) -> Transaction:
        """Insert a transaction and return it with assigned ID."""
        ticker = tx.ticker.strip().upper()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO transactions (ticker, tx_type, tx_date, units, price, amount, note)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticker,
                    tx.tx_type,
                    tx.tx_date.isoformat(),
                    tx.units,
                    tx.price,
                    tx.amount,
                    tx.note,
                ),
            )
            tx.id = cur.lastrowid
            tx.ticker = ticker
        return tx

    def list_transactions(self, ticker: str | None = None) -> list[Transaction]:
        """Fetch transactions ordered chronologically."""
        sql = "SELECT * FROM transactions"
        params: tuple[object, ...] = ()
        if ticker:
            sql += " WHERE ticker = ?"
            params = (ticker.strip().upper(),)
        sql += " ORDER BY tx_date ASC, id ASC"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            Transaction(
                id=r["id"],
                ticker=r["ticker"],
                tx_type=r["tx_type"],
                tx_date=date.fromisoformat(r["tx_date"]),
                units=r["units"],
                price=r["price"],
                amount=r["amount"],
                note=r["note"],
            )
            for r in rows
        ]

    def set_price(self, ticker: str, price: float) -> None:
        """Record latest valuation price for a ticker."""
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO market_prices (ticker, price) VALUES (?, ?)",
                (ticker.strip().upper(), price),
            )

    def get_prices(self) -> dict[str, float]:
        """Return `{ticker: current_price}` dictionary."""
        with self._connect() as conn:
            rows = conn.execute("SELECT ticker, price FROM market_prices").fetchall()
        return {r["ticker"]: float(r["price"]) for r in rows}
