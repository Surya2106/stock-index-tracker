"""
Service Interfaces Module

Defines abstract base classes for all services.
Following the Dependency Inversion Principle - high-level modules
(API routes) depend on these abstractions, not concrete implementations.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from pathlib import Path

from src.models.domain import (
    IndexConstituent,
    IndexPerformance,
    CompositionChange,
    IndexSnapshot,
)
from src.models.schemas import (
    BuildIndexResponse,
    IndexPerformanceResponse,
    IndexCompositionResponse,
    CompositionChangesResponse,
    ExportDataResponse,
)


class IIndexBuilderService(ABC):
    """
    Interface for index construction service.

    Responsible for building the equal-weighted index dynamically
    at API runtime based on daily market capitalization rankings.
    """

    @abstractmethod
    def build_index(
            self,
            start_date: date,
            end_date: date,
            index_size: int = 100
    ) -> BuildIndexResponse:
        """
        Build the equal-weighted index for a date range.

        This method:
        1. Selects top N stocks by market cap for each trading day
        2. Assigns equal weights (1/N) to each constituent
        3. Calculates daily and cumulative returns
        4. Persists compositions and performance
        5. Caches results in Redis

        Args:
            start_date: Start date for index construction
            end_date: End date for index construction
            index_size: Number of stocks in the index (default: 100)

        Returns:
            BuildIndexResponse with success status and metadata
        """
        pass

    @abstractmethod
    def build_index_for_date(
            self,
            target_date: date,
            index_size: int = 100,
            previous_snapshot: IndexSnapshot | None = None
    ) -> IndexSnapshot:
        """
        Build index for a single date.

        Args:
            target_date: Date to build index for
            index_size: Number of stocks in index
            previous_snapshot: Previous day's snapshot for return calculation

        Returns:
            IndexSnapshot for the date
        """
        pass

    @abstractmethod
    def calculate_equal_weights(
            self,
            constituents: list[IndexConstituent]
    ) -> list[IndexConstituent]:
        """
        Assign equal weights to all constituents.

        In an equal-weighted index, each stock has the same notional
        weight regardless of market cap.

        Args:
            constituents: List of index constituents

        Returns:
            Constituents with weights assigned
        """
        pass


class IIndexRetrievalService(ABC):
    """
    Interface for index data retrieval service.

    Handles retrieval of index performance and composition data,
    with caching for efficient repeated queries.
    """

    @abstractmethod
    def get_performance(
            self,
            start_date: date,
            end_date: date
    ) -> IndexPerformanceResponse:
        """
        Get index performance for a date range.

        Returns daily returns and cumulative returns.
        Results are cached in Redis.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            IndexPerformanceResponse with performance data
        """
        pass

    @abstractmethod
    def get_composition(
            self,
            target_date: date
    ) -> IndexCompositionResponse:
        """
        Get index composition for a specific date.

        Returns the 100-stock composition with weights and market caps.
        Results are cached in Redis.

        Args:
            target_date: Date to retrieve composition for

        Returns:
            IndexCompositionResponse with composition data
        """
        pass

    @abstractmethod
    def get_available_date_range(self) -> tuple[date, date] | None:
        """
        Get the date range for which index data is available.

        Returns:
            Tuple of (min_date, max_date) or None if no data
        """
        pass


class ICompositionService(ABC):
    """
    Interface for composition change tracking service.

    Detects and reports changes in index composition over time.
    """

    @abstractmethod
    def get_composition_changes(
            self,
            start_date: date,
            end_date: date
    ) -> CompositionChangesResponse:
        """
        Get composition changes for a date range.

        Lists all days when the index composition changed,
        with details on stocks that entered or exited.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            CompositionChangesResponse with change details
        """
        pass

    @abstractmethod
    def detect_changes(
            self,
            previous_date: date,
            current_date: date
    ) -> list[CompositionChange]:
        """
        Detect composition changes between two dates.

        Args:
            previous_date: Previous trading day
            current_date: Current trading day

        Returns:
            List of CompositionChange events
        """
        pass

    @abstractmethod
    def get_turnover_statistics(
            self,
            start_date: date,
            end_date: date
    ) -> dict:
        """
        Calculate turnover statistics for the period.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Dictionary with turnover metrics
        """
        pass


class IExportService(ABC):
    """
    Interface for data export service.

    Handles exporting index data to Excel format.
    """

    @abstractmethod
    def export_to_excel(
            self,
            start_date: date,
            end_date: date,
            include_performance: bool = True,
            include_compositions: bool = True,
            include_changes: bool = True
    ) -> ExportDataResponse:
        """
        Export index data to Excel file.

        Creates an Excel file with multiple sheets:
        - Performance: Daily and cumulative returns
        - Compositions: Daily constituent lists
        - Changes: Composition change events

        Args:
            start_date: Start date for export
            end_date: End date for export
            include_performance: Include performance sheet
            include_compositions: Include compositions sheet
            include_changes: Include changes sheet

        Returns:
            ExportDataResponse with file path and metadata
        """
        pass

    @abstractmethod
    def get_export_file_path(
            self,
            start_date: date,
            end_date: date
    ) -> Path:
        """
        Generate file path for export.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Path object for the export file
        """
        pass