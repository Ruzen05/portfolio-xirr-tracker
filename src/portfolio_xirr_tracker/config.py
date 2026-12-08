"""Configuration loader for Portfolio XIRR Tracker."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


class PortfolioConfig(BaseModel):
    """Database path and display currency."""

    db_path: Path = Field(default_factory=lambda: Path("data/portfolio.db"))
    currency: str = "USD"

    @classmethod
    def from_env(cls) -> PortfolioConfig:
        """Load settings from environment variables."""
        return cls(
            db_path=Path(os.getenv("XIRR_DB_PATH", "data/portfolio.db")),
            currency=os.getenv("XIRR_CURRENCY", "USD"),
        )
