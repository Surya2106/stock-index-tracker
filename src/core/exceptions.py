"""
Custom Exception Classes

This module defines a hierarchy of custom exceptions for the Stock Index Tracker.
Following the Open/Closed Principle - the base exception class is open for extension
but closed for modification.

Exception Hierarchy:
    StockIndexError (Base)
    ├── DataNotFoundError
    ├── DataProviderError
    ├── DatabaseError
    ├── CacheError
    ├── ValidationError
    └── IndexBuildError
"""
from __future__ import annotations

from typing import Any


class StockIndexError(Exception):
    """
    Base exception for all Stock Index Tracker errors.

    All custom exceptions in this application should inherit from this class
    to enable catching all application-specific errors with a single except clause.

    Attributes:
        message: Human-readable error description
        details: Optional dictionary with additional error context
        error_code: Optional error code for programmatic handling
    """

    def __init__(
            self,
            message: str,
            details: dict[str, Any] | None = None,
            error_code: str | None = None
    ):
        self.message = message
        self.details = details or {}
        self.error_code = error_code or "STOCK_INDEX_ERROR"
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        """Convert exception to dictionary for API responses."""
        return {
            "error": self.error_code,
            "message": self.message,
            "details": self.details
        }

    def __str__(self) -> str:
        if self.details:
            return f"{self.message} - Details: {self.details}"
        return self.message


class DataNotFoundError(StockIndexError):
    """
    Raised when requested data is not found in the database or cache.

    Examples:
        - No stock data for a specific date
        - No index composition for a given date
        - Stock symbol not found
    """

    def __init__(
            self,
            message: str,
            resource_type: str | None = None,
            resource_id: str | None = None,
            details: dict[str, Any] | None = None
    ):
        details = details or {}
        if resource_type:
            details["resource_type"] = resource_type
        if resource_id:
            details["resource_id"] = resource_id
        super().__init__(
            message=message,
            details=details,
            error_code="DATA_NOT_FOUND"
        )


class DataProviderError(StockIndexError):
    """
    Raised when there's an error fetching data from external providers.

    Examples:
        - Yahoo Finance API failure
        - Polygon API rate limit exceeded
        - Network timeout
    """

    def __init__(
            self,
            message: str,
            provider: str | None = None,
            status_code: int | None = None,
            details: dict[str, Any] | None = None
    ):
        details = details or {}
        if provider:
            details["provider"] = provider
        if status_code:
            details["status_code"] = status_code
        super().__init__(
            message=message,
            details=details,
            error_code="DATA_PROVIDER_ERROR"
        )


class DatabaseError(StockIndexError):
    """
    Raised when there's a database operation error.

    Examples:
        - Connection failure
        - Query execution error
        - Schema migration failure
    """

    def __init__(
            self,
            message: str,
            operation: str | None = None,
            table: str | None = None,
            details: dict[str, Any] | None = None
    ):
        details = details or {}
        if operation:
            details["operation"] = operation
        if table:
            details["table"] = table
        super().__init__(
            message=message,
            details=details,
            error_code="DATABASE_ERROR"
        )


class CacheError(StockIndexError):
    """
    Raised when there's a caching operation error.

    Examples:
        - Redis connection failure
        - Serialization error
        - Cache invalidation failure
    """

    def __init__(
            self,
            message: str,
            operation: str | None = None,
            key: str | None = None,
            details: dict[str, Any] | None = None
    ):
        details = details or {}
        if operation:
            details["operation"] = operation
        if key:
            details["cache_key"] = key
        super().__init__(
            message=message,
            details=details,
            error_code="CACHE_ERROR"
        )


class ValidationError(StockIndexError):
    """
    Raised when input validation fails.

    Examples:
        - Invalid date format
        - Date range out of bounds
        - Invalid stock symbol format
    """

    def __init__(
            self,
            message: str,
            field: str | None = None,
            value: Any = None,
            details: dict[str, Any] | None = None
    ):
        details = details or {}
        if field:
            details["field"] = field
        if value is not None:
            details["invalid_value"] = str(value)
        super().__init__(
            message=message,
            details=details,
            error_code="VALIDATION_ERROR"
        )


class IndexBuildError(StockIndexError):
    """
    Raised when there's an error building the stock index.

    Examples:
        - Insufficient stocks for index construction
        - Missing market cap data
        - Calculation error during weighting
    """

    def __init__(
            self,
            message: str,
            date: str | None = None,
            stocks_available: int | None = None,
            details: dict[str, Any] | None = None
    ):
        details = details or {}
        if date:
            details["date"] = date
        if stocks_available is not None:
            details["stocks_available"] = stocks_available
        super().__init__(
            message=message,
            details=details,
            error_code="INDEX_BUILD_ERROR"
        )


class ExportError(StockIndexError):
    """
    Raised when there's an error exporting data.

    Examples:
        - File write permission error
        - Excel formatting error
        - Disk space exhausted
    """

    def __init__(
            self,
            message: str,
            export_type: str | None = None,
            file_path: str | None = None,
            details: dict[str, Any] | None = None
    ):
        details = details or {}
        if export_type:
            details["export_type"] = export_type
        if file_path:
            details["file_path"] = file_path
        super().__init__(
            message=message,
            details=details,
            error_code="EXPORT_ERROR"
        )