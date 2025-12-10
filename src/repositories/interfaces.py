"""
Repository Interfaces Module

Defines abstract base classes (interfaces) for repository implementations.
Following the Dependency Inversion Principle - high-level modules depend
on abstractions, not concrete implementations.

These interfaces define the contract that any repository implementation
must fulfill, enabling easy swapping of implementations (e.g., for testing).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Sequence

from src.models.domain import (
    Stock,
    DailyStockData,
    IndexConstituent,
    IndexPerformance,
    CompositionChange,
)


class IStockRepository(ABC):
    """
    Interface for stock data repository operations.

    Handles persistence and retrieval of stock metadata and daily data.
    """

    @abstractmethod
    def save_stock_metadata(self, stock: Stock) -> None:
        """
        Save or update stock metadata.

        Args:
            stock: Stock entity to save
        """
        pass

    @abstractmethod
    def save_stock_metadata_batch(self, stocks: Sequence[Stock]) -> int:
        """
        Save multiple stock metadata records in batch.

        Args:
            stocks: Sequence of Stock entities

        Returns:
            Number of records saved
        """
        pass

    @abstractmethod
    def get_stock_metadata(self, symbol: str) -> Stock | None:
        """
        Get stock metadata by symbol.

        Args:
            symbol: Stock ticker symbol

        Returns:
            Stock entity or None if not found
        """
        pass

    @abstractmethod
    def get_all_stock_symbols(self) -> list[str]:
        """
        Get all stock symbols in the database.

        Returns:
            List of stock symbols
        """
        pass

    @abstractmethod
    def save_daily_data(self, data: DailyStockData) -> None:
        """
        Save daily stock data.

        Args:
            data: DailyStockData entity to save
        """
        pass

    @abstractmethod
    def save_daily_data_batch(self, data_list: Sequence[DailyStockData]) -> int:
        """
        Save multiple daily stock data records in batch.

        Args:
            data_list: Sequence of DailyStockData entities

        Returns:
            Number of records saved
        """
        pass

    @abstractmethod
    def get_daily_data(self, symbol: str, target_date: date) -> DailyStockData | None:
        """
        Get daily data for a stock on a specific date.

        Args:
            symbol: Stock ticker symbol
            target_date: Date to retrieve

        Returns:
            DailyStockData entity or None if not found
        """
        pass

    @abstractmethod
    def get_daily_data_range(
            self,
            symbol: str,
            start_date: date,
            end_date: date
    ) -> list[DailyStockData]:
        """
        Get daily data for a stock within a date range.

        Args:
            symbol: Stock ticker symbol
            start_date: Start date (inclusive)
            end_date: End date (inclusive)

        Returns:
            List of DailyStockData entities
        """
        pass

    @abstractmethod
    def get_all_stocks_for_date(self, target_date: date) -> list[DailyStockData]:
        """
        Get daily data for all stocks on a specific date.

        Args:
            target_date: Date to retrieve

        Returns:
            List of DailyStockData entities
        """
        pass

    @abstractmethod
    def get_top_stocks_by_market_cap(
            self,
            target_date: date,
            limit: int = 100
    ) -> list[DailyStockData]:
        """
        Get top N stocks by market cap for a specific date.

        Args:
            target_date: Date to retrieve
            limit: Number of stocks to return

        Returns:
            List of DailyStockData entities sorted by market cap descending
        """
        pass

    @abstractmethod
    def get_available_dates(self) -> list[date]:
        """
        Get all dates with available stock data.

        Returns:
            List of dates sorted ascending
        """
        pass

    @abstractmethod
    def get_date_range(self) -> tuple[date, date] | None:
        """
        Get the date range of available data.

        Returns:
            Tuple of (min_date, max_date) or None if no data
        """
        pass

    @abstractmethod
    def count_stocks_for_date(self, target_date: date) -> int:
        """
        Count stocks with data for a specific date.

        Args:
            target_date: Date to check

        Returns:
            Number of stocks
        """
        pass


class IIndexRepository(ABC):
    """
    Interface for index data repository operations.

    Handles persistence and retrieval of index compositions,
    performance metrics, and composition changes.
    """

    # =========================================================================
    # Index Composition Methods
    # =========================================================================

    @abstractmethod
    def save_composition(self, constituents: Sequence[IndexConstituent]) -> int:
        """
        Save index composition for a date.

        Args:
            constituents: Sequence of IndexConstituent entities

        Returns:
            Number of records saved
        """
        pass

    @abstractmethod
    def get_composition(self, target_date: date) -> list[IndexConstituent]:
        """
        Get index composition for a specific date.

        Args:
            target_date: Date to retrieve

        Returns:
            List of IndexConstituent entities sorted by rank
        """
        pass

    @abstractmethod
    def get_compositions_range(
            self,
            start_date: date,
            end_date: date
    ) -> dict[date, list[IndexConstituent]]:
        """
        Get index compositions for a date range.

        Args:
            start_date: Start date (inclusive)
            end_date: End date (inclusive)

        Returns:
            Dictionary mapping dates to constituent lists
        """
        pass

    @abstractmethod
    def delete_composition(self, target_date: date) -> int:
        """
        Delete index composition for a date.

        Args:
            target_date: Date to delete

        Returns:
            Number of records deleted
        """
        pass

    @abstractmethod
    def composition_exists(self, target_date: date) -> bool:
        """
        Check if composition exists for a date.

        Args:
            target_date: Date to check

        Returns:
            True if composition exists
        """
        pass

    # =========================================================================
    # Index Performance Methods
    # =========================================================================

    @abstractmethod
    def save_performance(self, performance: IndexPerformance) -> None:
        """
        Save index performance for a date.

        Args:
            performance: IndexPerformance entity to save
        """
        pass

    @abstractmethod
    def save_performance_batch(
            self,
            performances: Sequence[IndexPerformance]
    ) -> int:
        """
        Save multiple index performance records.

        Args:
            performances: Sequence of IndexPerformance entities

        Returns:
            Number of records saved
        """
        pass

    @abstractmethod
    def get_performance(self, target_date: date) -> IndexPerformance | None:
        """
        Get index performance for a specific date.

        Args:
            target_date: Date to retrieve

        Returns:
            IndexPerformance entity or None if not found
        """
        pass

    @abstractmethod
    def get_performance_range(
            self,
            start_date: date,
            end_date: date
    ) -> list[IndexPerformance]:
        """
        Get index performance for a date range.

        Args:
            start_date: Start date (inclusive)
            end_date: End date (inclusive)

        Returns:
            List of IndexPerformance entities sorted by date
        """
        pass

    @abstractmethod
    def delete_performance(self, target_date: date) -> bool:
        """
        Delete index performance for a date.

        Args:
            target_date: Date to delete

        Returns:
            True if deleted
        """
        pass

    @abstractmethod
    def get_latest_performance(self) -> IndexPerformance | None:
        """
        Get the most recent index performance.

        Returns:
            Most recent IndexPerformance or None
        """
        pass

    # =========================================================================
    # Composition Changes Methods
    # =========================================================================

    @abstractmethod
    def save_composition_changes(
            self,
            changes: Sequence[CompositionChange]
    ) -> int:
        """
        Save composition changes.

        Args:
            changes: Sequence of CompositionChange entities

        Returns:
            Number of records saved
        """
        pass

    @abstractmethod
    def get_composition_changes(
            self,
            target_date: date
    ) -> list[CompositionChange]:
        """
        Get composition changes for a specific date.

        Args:
            target_date: Date to retrieve

        Returns:
            List of CompositionChange entities
        """
        pass

    @abstractmethod
    def get_composition_changes_range(
            self,
            start_date: date,
            end_date: date
    ) -> list[CompositionChange]:
        """
        Get composition changes for a date range.

        Args:
            start_date: Start date (inclusive)
            end_date: End date (inclusive)

        Returns:
            List of CompositionChange entities sorted by date
        """
        pass

    @abstractmethod
    def delete_composition_changes(self, target_date: date) -> int:
        """
        Delete composition changes for a date.

        Args:
            target_date: Date to delete

        Returns:
            Number of records deleted
        """
        pass

    # =========================================================================
    # Utility Methods
    # =========================================================================

    @abstractmethod
    def get_index_date_range(self) -> tuple[date, date] | None:
        """
        Get the date range of index data.

        Returns:
            Tuple of (min_date, max_date) or None if no data
        """
        pass

    @abstractmethod
    def get_trading_days(
            self,
            start_date: date,
            end_date: date
    ) -> list[date]:
        """
        Get all trading days with index data in range.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            List of dates with index data
        """
        pass

    @abstractmethod
    def clear_index_data(
            self,
            start_date: date,
            end_date: date
    ) -> dict[str, int]:
        """
        Clear all index data for a date range.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Dictionary with counts of deleted records by table
        """
        pass