"""
Domain Models Module

This module defines domain models that represent core business entities.
These are pure Python dataclasses used for business logic, separate from
API schemas (Pydantic) and database models.

Follows the Single Responsibility Principle - domain models handle only
business entity representation and basic validation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal


@dataclass
class Stock:
    """
    Represents a stock with metadata.

    Attributes:
        symbol: Stock ticker symbol (e.g., AAPL)
        company_name: Full company name
        sector: Business sector classification
        industry: Industry classification
        exchange: Stock exchange (e.g., NASDAQ, NYSE)
        created_at: When the record was created
        updated_at: When the record was last updated
    """
    symbol: str
    company_name: str | None = None
    sector: str | None = None
    industry: str | None = None
    exchange: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def __post_init__(self):
        """Normalize symbol to uppercase."""
        self.symbol = self.symbol.upper()

    def __hash__(self):
        return hash(self.symbol)

    def __eq__(self, other):
        if isinstance(other, Stock):
            return self.symbol == other.symbol
        return False


@dataclass
class DailyStockData:
    """
    Represents daily stock price and market cap data.

    Attributes:
        symbol: Stock ticker symbol
        date: Trading date
        open_price: Opening price
        high_price: Day's high price
        low_price: Day's low price
        close_price: Closing price
        adjusted_close: Adjusted closing price (for splits/dividends)
        volume: Trading volume
        market_cap: Market capitalization
        shares_outstanding: Number of shares outstanding
    """
    symbol: str
    date: date
    close_price: float
    market_cap: float
    open_price: float | None = None
    high_price: float | None = None
    low_price: float | None = None
    adjusted_close: float | None = None
    volume: int | None = None
    shares_outstanding: int | None = None

    def __post_init__(self):
        """Validate and normalize data."""
        self.symbol = self.symbol.upper()
        if self.close_price <= 0:
            raise ValueError(f"Close price must be positive: {self.close_price}")
        if self.market_cap <= 0:
            raise ValueError(f"Market cap must be positive: {self.market_cap}")

    @property
    def daily_range(self) -> float | None:
        """Calculate the daily price range."""
        if self.high_price is not None and self.low_price is not None:
            return self.high_price - self.low_price
        return None

    @property
    def daily_range_percent(self) -> float | None:
        """Calculate the daily range as a percentage of close price."""
        if self.daily_range is not None:
            return (self.daily_range / self.close_price) * 100
        return None


@dataclass
class IndexConstituent:
    """
    Represents a single stock within the index on a given date.

    Attributes:
        date: Composition date
        symbol: Stock ticker symbol
        market_cap: Market capitalization
        market_cap_rank: Rank by market cap (1 = largest)
        weight: Portfolio weight (equal weight = 1/index_size)
        close_price: Closing price on this date
        notional_value: Notional exposure value
        company_name: Company name (for display)
    """
    date: date
    symbol: str
    market_cap: float
    market_cap_rank: int
    weight: float
    close_price: float
    notional_value: float | None = None
    company_name: str | None = None

    def __post_init__(self):
        """Validate constituent data."""
        self.symbol = self.symbol.upper()
        if self.market_cap_rank < 1:
            raise ValueError(f"Market cap rank must be >= 1: {self.market_cap_rank}")
        # Allow weight of 0.0 for initial creation (will be set by calculate_equal_weights)
        if self.weight < 0 or self.weight > 1:
            raise ValueError(f"Weight must be between 0 and 1: {self.weight}")

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "date": self.date.isoformat(),
            "symbol": self.symbol,
            "company_name": self.company_name,
            "market_cap": self.market_cap,
            "market_cap_rank": self.market_cap_rank,
            "weight": self.weight,
            "close_price": self.close_price,
            "notional_value": self.notional_value
        }


@dataclass
class IndexPerformance:
    """
    Represents index-level performance for a single day.

    The index starts at 100 and changes based on the equal-weighted
    returns of its constituents.

    Attributes:
        date: Trading date
        index_value: Index level (starts at 100)
        daily_return: Daily percentage return (e.g., 0.01 = 1%)
        cumulative_return: Cumulative return from inception
        total_market_cap: Sum of constituent market caps
        num_constituents: Number of stocks in the index
    """
    date: date
    index_value: float
    num_constituents: int
    daily_return: float | None = None
    cumulative_return: float | None = None
    total_market_cap: float | None = None

    def __post_init__(self):
        """Validate performance data."""
        if self.index_value <= 0:
            raise ValueError(f"Index value must be positive: {self.index_value}")
        if self.num_constituents < 1:
            raise ValueError(f"Must have at least 1 constituent: {self.num_constituents}")

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "date": self.date.isoformat(),
            "index_value": round(self.index_value, 4),
            "daily_return": round(self.daily_return, 6) if self.daily_return else None,
            "cumulative_return": round(self.cumulative_return, 6) if self.cumulative_return else None,
            "total_market_cap": self.total_market_cap,
            "num_constituents": self.num_constituents
        }


@dataclass
class CompositionChange:
    """
    Represents a change in index composition.

    Tracks when stocks enter or exit the top 100 by market cap.

    Attributes:
        date: Date of the change
        symbol: Stock ticker symbol
        change_type: Either "ENTERED" or "EXITED"
        previous_rank: Rank before change (None if entering)
        new_rank: Rank after change (None if exiting)
        market_cap: Market cap at time of change
        company_name: Company name (for display)
    """
    date: date
    symbol: str
    change_type: Literal["ENTERED", "EXITED"]
    previous_rank: int | None = None
    new_rank: int | None = None
    market_cap: float | None = None
    company_name: str | None = None

    def __post_init__(self):
        """Validate change data."""
        self.symbol = self.symbol.upper()
        if self.change_type not in ("ENTERED", "EXITED"):
            raise ValueError(f"Invalid change type: {self.change_type}")

        # Validate rank consistency
        if self.change_type == "ENTERED" and self.new_rank is None:
            raise ValueError("ENTERED change must have new_rank")
        if self.change_type == "EXITED" and self.previous_rank is None:
            raise ValueError("EXITED change must have previous_rank")

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "date": self.date.isoformat(),
            "symbol": self.symbol,
            "company_name": self.company_name,
            "change_type": self.change_type,
            "previous_rank": self.previous_rank,
            "new_rank": self.new_rank,
            "market_cap": self.market_cap
        }


@dataclass
class IndexSnapshot:
    """
    Complete snapshot of the index for a single date.

    Combines composition and performance data for a given date.
    Used for building index history and exporting data.

    Attributes:
        date: Snapshot date
        constituents: List of index constituents
        performance: Index performance metrics
        changes: List of composition changes on this date
    """
    date: date
    constituents: list[IndexConstituent] = field(default_factory=list)
    performance: IndexPerformance | None = None
    changes: list[CompositionChange] = field(default_factory=list)

    @property
    def num_constituents(self) -> int:
        """Get number of constituents."""
        return len(self.constituents)

    @property
    def total_market_cap(self) -> float:
        """Calculate total market cap of constituents."""
        return sum(c.market_cap for c in self.constituents)

    @property
    def symbols(self) -> set[str]:
        """Get set of constituent symbols."""
        return {c.symbol for c in self.constituents}

    def get_constituent(self, symbol: str) -> IndexConstituent | None:
        """Get a specific constituent by symbol."""
        for c in self.constituents:
            if c.symbol == symbol.upper():
                return c
        return None

    def has_changes(self) -> bool:
        """Check if there were composition changes on this date."""
        return len(self.changes) > 0

    def get_entries(self) -> list[CompositionChange]:
        """Get stocks that entered the index."""
        return [c for c in self.changes if c.change_type == "ENTERED"]

    def get_exits(self) -> list[CompositionChange]:
        """Get stocks that exited the index."""
        return [c for c in self.changes if c.change_type == "EXITED"]

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "date": self.date.isoformat(),
            "num_constituents": self.num_constituents,
            "total_market_cap": self.total_market_cap,
            "constituents": [c.to_dict() for c in self.constituents],
            "performance": self.performance.to_dict() if self.performance else None,
            "changes": [c.to_dict() for c in self.changes]
        }


@dataclass
class StockUniverse:
    """
    Represents the universe of stocks available for index construction.

    Attributes:
        date: Date of the universe
        stocks: Dictionary mapping symbol to DailyStockData
    """
    date: date
    stocks: dict[str, DailyStockData] = field(default_factory=dict)

    def add_stock(self, stock_data: DailyStockData) -> None:
        """Add a stock to the universe."""
        self.stocks[stock_data.symbol] = stock_data

    def get_top_by_market_cap(self, n: int) -> list[DailyStockData]:
        """
        Get top N stocks by market cap.

        Args:
            n: Number of stocks to return

        Returns:
            List of DailyStockData sorted by market cap descending
        """
        sorted_stocks = sorted(
            self.stocks.values(),
            key=lambda x: x.market_cap,
            reverse=True
        )
        return sorted_stocks[:n]

    def __len__(self) -> int:
        return len(self.stocks)

    def __contains__(self, symbol: str) -> bool:
        return symbol.upper() in self.stocks