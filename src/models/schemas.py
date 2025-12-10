"""
Pydantic Schemas Module

This module defines all request and response schemas for the API.
Uses Pydantic v2 for data validation and serialization.

Follows the Interface Segregation Principle - separate schemas for
different API endpoints rather than one large schema.
"""
from __future__ import annotations

import datetime as dt
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# =============================================================================
# Request Schemas
# =============================================================================

class DateRangeParams(BaseModel):
    """
    Common date range parameters for API queries.

    Attributes:
        start_date: Start date for the query (inclusive)
        end_date: End date for the query (inclusive)
    """
    start_date: dt.date = Field(
        ...,
        description="Start date (YYYY-MM-DD format)",
        examples=["2024-01-01"]
    )
    end_date: dt.date = Field(
        ...,
        description="End date (YYYY-MM-DD format)",
        examples=["2024-01-31"]
    )

    @model_validator(mode="after")
    def validate_date_range(self) -> "DateRangeParams":
        """Ensure start_date is not after end_date."""
        if self.start_date > self.end_date:
            raise ValueError("start_date must be before or equal to end_date")
        return self

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        """Parse date from string if needed."""
        if isinstance(v, str):
            return dt.date.fromisoformat(v)
        return v


class BuildIndexRequest(BaseModel):
    """
    Request schema for POST /build-index endpoint.

    Attributes:
        start_date: Start date for index construction
        end_date: Optional end date (defaults to start_date if not provided)
    """
    start_date: dt.date = Field(
        ...,
        description="Start date for index construction (YYYY-MM-DD)",
        examples=["2024-01-01"]
    )
    end_date: Optional[dt.date] = Field(
        default=None,
        description="End date for index construction. If not provided, uses start_date",
        examples=["2024-01-31"]
    )

    @model_validator(mode="after")
    def set_default_end_date(self) -> "BuildIndexRequest":
        """Set end_date to start_date if not provided."""
        if self.end_date is None:
            self.end_date = self.start_date
        if self.start_date > self.end_date:
            raise ValueError("start_date must be before or equal to end_date")
        return self

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        """Parse date from string if needed."""
        if isinstance(v, str):
            return dt.date.fromisoformat(v)
        return v


class ExportDataRequest(BaseModel):
    """
    Request schema for POST /export-data endpoint.

    Attributes:
        start_date: Start date for export range
        end_date: End date for export range
        include_performance: Include index performance sheet
        include_compositions: Include daily compositions sheet
        include_changes: Include composition changes sheet
    """
    start_date: dt.date = Field(
        ...,
        description="Start date for export (YYYY-MM-DD)",
        examples=["2024-01-01"]
    )
    end_date: dt.date = Field(
        ...,
        description="End date for export (YYYY-MM-DD)",
        examples=["2024-01-31"]
    )
    include_performance: bool = Field(
        default=True,
        description="Include index performance data"
    )
    include_compositions: bool = Field(
        default=True,
        description="Include daily compositions data"
    )
    include_changes: bool = Field(
        default=True,
        description="Include composition changes data"
    )

    @model_validator(mode="after")
    def validate_date_range(self) -> "ExportDataRequest":
        """Ensure valid date range and at least one export option."""
        if self.start_date > self.end_date:
            raise ValueError("start_date must be before or equal to end_date")
        if not any([self.include_performance, self.include_compositions, self.include_changes]):
            raise ValueError("At least one export option must be selected")
        return self

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        """Parse date from string if needed."""
        if isinstance(v, str):
            return dt.date.fromisoformat(v)
        return v


# =============================================================================
# Response Schemas - Stock Information
# =============================================================================

class StockInfo(BaseModel):
    """
    Basic stock information.

    Attributes:
        symbol: Stock ticker symbol
        company_name: Company name
        sector: Business sector
        industry: Industry classification
    """
    symbol: str = Field(..., description="Stock ticker symbol", examples=["AAPL"])
    company_name: Optional[str] = Field(None, description="Company name", examples=["Apple Inc."])
    sector: Optional[str] = Field(None, description="Business sector", examples=["Technology"])
    industry: Optional[str] = Field(None, description="Industry", examples=["Consumer Electronics"])


# =============================================================================
# Response Schemas - Index Composition
# =============================================================================

class IndexCompositionItem(BaseModel):
    """
    Single stock in index composition.

    Attributes:
        rank: Position in index by market cap (1-100)
        symbol: Stock ticker symbol
        company_name: Company name
        market_cap: Market capitalization in USD
        weight: Portfolio weight (equal weight = 1/100 = 0.01)
        close_price: Closing price on the date
    """
    rank: int = Field(..., ge=1, description="Market cap rank", examples=[1])
    symbol: str = Field(..., description="Stock ticker symbol", examples=["AAPL"])
    company_name: Optional[str] = Field(None, description="Company name", examples=["Apple Inc."])
    market_cap: float = Field(..., description="Market cap in USD", examples=[3000000000000])
    weight: float = Field(..., ge=0, le=1, description="Portfolio weight", examples=[0.01])
    close_price: float = Field(..., description="Closing price", examples=[185.50])

    class Config:
        json_schema_extra = {
            "example": {
                "rank": 1,
                "symbol": "AAPL",
                "company_name": "Apple Inc.",
                "market_cap": 3000000000000,
                "weight": 0.01,
                "close_price": 185.50
            }
        }


class IndexCompositionResponse(BaseModel):
    """
    Response for GET /index-composition endpoint.

    Attributes:
        date: Composition date
        total_market_cap: Sum of all constituent market caps
        num_constituents: Number of stocks in index
        constituents: List of index constituents
    """
    date: dt.date = Field(..., description="Composition date")
    total_market_cap: float = Field(..., description="Total market cap of index")
    num_constituents: int = Field(..., description="Number of constituents")
    constituents: List[IndexCompositionItem] = Field(..., description="Index constituents")

    class Config:
        json_schema_extra = {
            "example": {
                "date": "2024-01-15",
                "total_market_cap": 45000000000000,
                "num_constituents": 100,
                "constituents": [
                    {
                        "rank": 1,
                        "symbol": "AAPL",
                        "company_name": "Apple Inc.",
                        "market_cap": 3000000000000,
                        "weight": 0.01,
                        "close_price": 185.50
                    }
                ]
            }
        }


# =============================================================================
# Response Schemas - Index Performance
# =============================================================================

class IndexPerformanceItem(BaseModel):
    """
    Single day's index performance.

    Attributes:
        date: Trading date
        index_value: Index level (starts at 100)
        daily_return: Daily percentage return
        cumulative_return: Cumulative return from inception
    """
    date: dt.date = Field(..., description="Trading date")
    index_value: float = Field(..., description="Index value", examples=[102.5])
    daily_return: Optional[float] = Field(
        None,
        description="Daily return percentage",
        examples=[0.025]
    )
    cumulative_return: Optional[float] = Field(
        None,
        description="Cumulative return from inception",
        examples=[0.025]
    )

    class Config:
        json_schema_extra = {
            "example": {
                "date": "2024-01-15",
                "index_value": 102.5,
                "daily_return": 0.0025,
                "cumulative_return": 0.025
            }
        }


class IndexPerformanceResponse(BaseModel):
    """
    Response for GET /index-performance endpoint.

    Attributes:
        start_date: Start of performance period
        end_date: End of performance period
        total_return: Total return over the period
        trading_days: Number of trading days
        performance: Daily performance records
    """
    start_date: dt.date = Field(..., description="Period start date")
    end_date: dt.date = Field(..., description="Period end date")
    total_return: Optional[float] = Field(None, description="Total period return")
    trading_days: int = Field(..., description="Number of trading days")
    performance: List[IndexPerformanceItem] = Field(..., description="Daily performance")

    class Config:
        json_schema_extra = {
            "example": {
                "start_date": "2024-01-01",
                "end_date": "2024-01-31",
                "total_return": 0.035,
                "trading_days": 21,
                "performance": []
            }
        }


# =============================================================================
# Response Schemas - Composition Changes
# =============================================================================

class CompositionChangeItem(BaseModel):
    """
    Single composition change event.

    Attributes:
        date: Date of change
        symbol: Stock ticker symbol
        company_name: Company name
        change_type: Type of change (ENTERED or EXITED)
        previous_rank: Rank before change (None for new entries)
        new_rank: Rank after change (None for exits)
        market_cap: Market cap at time of change
    """
    date: dt.date = Field(..., description="Date of change")
    symbol: str = Field(..., description="Stock ticker symbol")
    company_name: Optional[str] = Field(None, description="Company name")
    change_type: Literal["ENTERED", "EXITED"] = Field(
        ...,
        description="Type of change"
    )
    previous_rank: Optional[int] = Field(None, description="Previous rank")
    new_rank: Optional[int] = Field(None, description="New rank")
    market_cap: Optional[float] = Field(None, description="Market cap at change")

    class Config:
        json_schema_extra = {
            "example": {
                "date": "2024-01-15",
                "symbol": "NVDA",
                "company_name": "NVIDIA Corporation",
                "change_type": "ENTERED",
                "previous_rank": None,
                "new_rank": 5,
                "market_cap": 1200000000000
            }
        }


class CompositionChangesResponse(BaseModel):
    """
    Response for GET /composition-changes endpoint.

    Attributes:
        start_date: Start of period
        end_date: End of period
        total_changes: Total number of changes
        days_with_changes: Number of days with changes
        changes: List of all changes
    """
    start_date: dt.date = Field(..., description="Period start date")
    end_date: dt.date = Field(..., description="Period end date")
    total_changes: int = Field(..., description="Total number of changes")
    days_with_changes: int = Field(..., description="Days with composition changes")
    changes: List[CompositionChangeItem] = Field(..., description="All changes")

    class Config:
        json_schema_extra = {
            "example": {
                "start_date": "2024-01-01",
                "end_date": "2024-01-31",
                "total_changes": 12,
                "days_with_changes": 5,
                "changes": []
            }
        }


# =============================================================================
# Response Schemas - Build Index
# =============================================================================

class BuildIndexResponse(BaseModel):
    """
    Response for POST /build-index endpoint.

    Attributes:
        success: Whether index was built successfully
        start_date: Start date of built index
        end_date: End date of built index
        trading_days_processed: Number of trading days processed
        message: Status message
    """
    success: bool = Field(..., description="Build success status")
    start_date: dt.date = Field(..., description="Index start date")
    end_date: dt.date = Field(..., description="Index end date")
    trading_days_processed: int = Field(..., description="Days processed")
    message: str = Field(..., description="Status message")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "start_date": "2024-01-01",
                "end_date": "2024-01-31",
                "trading_days_processed": 21,
                "message": "Index built successfully for 21 trading days"
            }
        }


# =============================================================================
# Response Schemas - Export Data
# =============================================================================

class ExportDataResponse(BaseModel):
    """
    Response for POST /export-data endpoint.

    Attributes:
        success: Whether export was successful
        file_path: Path to exported file
        file_name: Name of exported file
        file_size_bytes: Size of file in bytes
        sheets_included: List of sheets in the Excel file
    """
    success: bool = Field(..., description="Export success status")
    file_path: str = Field(..., description="Path to exported file")
    file_name: str = Field(..., description="File name")
    file_size_bytes: int = Field(..., description="File size in bytes")
    sheets_included: List[str] = Field(..., description="Sheets in Excel file")
    download_url: str = Field(..., description="URL to download the file")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "file_path": "/exports/index_export_2024-01-01_2024-01-31.xlsx",
                "file_name": "index_export_2024-01-01_2024-01-31.xlsx",
                "file_size_bytes": 125000,
                "sheets_included": ["Performance", "Compositions", "Changes"],
                "download_url": "/downloads/index_export_2024-01-01_2024-01-31.xlsx"
            }
        }


# =============================================================================
# Response Schemas - Utility
# =============================================================================

class HealthCheckResponse(BaseModel):
    """
    Response for GET /health endpoint.

    Attributes:
        status: Service status
        database: Database connection status
        cache: Cache connection status
        timestamp: Current server timestamp
    """
    status: Literal["healthy", "degraded", "unhealthy"] = Field(
        ...,
        description="Overall service status"
    )
    database: Literal["connected", "disconnected"] = Field(
        ...,
        description="Database status"
    )
    cache: Literal["connected", "disconnected"] = Field(
        ...,
        description="Cache status"
    )
    timestamp: dt.datetime = Field(..., description="Server timestamp")
    version: str = Field(..., description="API version")

    class Config:
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "database": "connected",
                "cache": "connected",
                "timestamp": "2024-01-15T10:30:00Z",
                "version": "1.0.0"
            }
        }


class ErrorResponse(BaseModel):
    """
    Standard error response schema.

    Attributes:
        error: Error code
        message: Human-readable error message
        details: Additional error context
    """
    error: str = Field(..., description="Error code")
    message: str = Field(..., description="Error message")
    details: Optional[dict] = Field(None, description="Additional details")

    class Config:
        json_schema_extra = {
            "example": {
                "error": "VALIDATION_ERROR",
                "message": "Invalid date range provided",
                "details": {"field": "start_date", "issue": "Date is in the future"}
            }
        }