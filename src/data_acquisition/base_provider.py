"""
Base Data Provider Module

Defines the abstract interface for all data providers.
Implements the Strategy Pattern - different providers can be
swapped without changing the client code.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Sequence

from src.models.domain import Stock, DailyStockData


@dataclass
class StockDataResult:
    """
    Result container for stock data fetching operations.

    Attributes:
        success: Whether the operation was successful
        stock: Stock metadata (if available)
        daily_data: List of daily stock data records
        errors: List of error messages encountered
        symbols_fetched: Number of symbols successfully fetched
        symbols_failed: Number of symbols that failed
    """
    success: bool = True
    stock: Stock | None = None
    daily_data: list[DailyStockData] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    symbols_fetched: int = 0
    symbols_failed: int = 0

    def add_error(self, error: str) -> None:
        """Add an error message."""
        self.errors.append(error)
        self.success = False

    def merge(self, other: "StockDataResult") -> "StockDataResult":
        """Merge another result into this one."""
        self.daily_data.extend(other.daily_data)
        self.errors.extend(other.errors)
        self.symbols_fetched += other.symbols_fetched
        self.symbols_failed += other.symbols_failed
        if not other.success:
            self.success = False
        return self


class BaseDataProvider(ABC):
    """
    Abstract base class for stock data providers.

    Defines the interface that all data providers must implement.
    Enables easy swapping of data sources (Strategy Pattern).

    Attributes:
        name: Provider name for logging
        rate_limit_delay: Delay between API calls in seconds
    """

    def __init__(self, name: str, rate_limit_delay: float = 0.1):
        """
        Initialize the data provider.

        Args:
            name: Provider name
            rate_limit_delay: Delay between API calls
        """
        self.name = name
        self.rate_limit_delay = rate_limit_delay

    @abstractmethod
    def get_stock_universe(self) -> list[str]:
        """
        Get the universe of stock symbols to fetch.

        Returns a list of stock symbols that represent the investable
        universe. For US stocks, this typically includes S&P 500,
        NASDAQ 100, and other large-cap stocks.

        Returns:
            List of stock ticker symbols
        """
        pass

    @abstractmethod
    def fetch_stock_data(
            self,
            symbol: str,
            start_date: date,
            end_date: date
    ) -> StockDataResult:
        """
        Fetch historical data for a single stock.

        Args:
            symbol: Stock ticker symbol
            start_date: Start date for historical data
            end_date: End date for historical data

        Returns:
            StockDataResult containing stock metadata and daily data
        """
        pass

    @abstractmethod
    def fetch_multiple_stocks(
            self,
            symbols: Sequence[str],
            start_date: date,
            end_date: date,
            progress_callback: callable | None = None
    ) -> StockDataResult:
        """
        Fetch historical data for multiple stocks.

        Args:
            symbols: List of stock ticker symbols
            start_date: Start date for historical data
            end_date: End date for historical data
            progress_callback: Optional callback for progress updates

        Returns:
            StockDataResult containing all fetched data
        """
        pass

    @abstractmethod
    def fetch_current_market_caps(
            self,
            symbols: Sequence[str]
    ) -> dict[str, float]:
        """
        Fetch current market capitalizations for symbols.

        Args:
            symbols: List of stock ticker symbols

        Returns:
            Dictionary mapping symbol to market cap
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """
        Check if the data provider is available and configured.

        Returns:
            True if provider is ready to use
        """
        pass

    def get_trading_days(
            self,
            start_date: date,
            end_date: date
    ) -> list[date]:
        """
        Get list of trading days in date range.

        Default implementation returns all weekdays.
        Subclasses can override with actual trading calendar.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            List of trading dates
        """
        from datetime import timedelta

        trading_days = []
        current = start_date

        while current <= end_date:
            # Weekday: Monday=0, Sunday=6
            if current.weekday() < 5:  # Monday to Friday
                trading_days.append(current)
            current += timedelta(days=1)

        return trading_days

    def validate_date_range(
            self,
            start_date: date,
            end_date: date
    ) -> tuple[bool, str]:
        """
        Validate the requested date range.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Tuple of (is_valid, error_message)
        """
        today = date.today()

        if start_date > end_date:
            return False, "Start date must be before or equal to end date"

        if end_date > today:
            return False, f"End date cannot be in the future (today is {today})"

        # Most providers have limited historical data
        min_date = date(2010, 1, 1)
        if start_date < min_date:
            return False, f"Start date cannot be before {min_date}"

        return True, ""

    def __str__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name})"

    def __repr__(self) -> str:
        return self.__str__()