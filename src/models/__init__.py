"""
Models Module

Contains Pydantic schemas for API request/response validation
and domain models for business logic.
"""

from src.models.schemas import (
    # Request Schemas
    BuildIndexRequest,
    ExportDataRequest,
    DateRangeParams,
    # Response Schemas
    StockInfo,
    IndexCompositionItem,
    IndexCompositionResponse,
    IndexPerformanceItem,
    IndexPerformanceResponse,
    CompositionChangeItem,
    CompositionChangesResponse,
    BuildIndexResponse,
    ExportDataResponse,
    HealthCheckResponse,
    ErrorResponse,
)

from src.models.domain import (
    Stock,
    DailyStockData,
    IndexConstituent,
    IndexPerformance,
    CompositionChange,
    IndexSnapshot,
)

__all__ = [
    # Request Schemas
    "BuildIndexRequest",
    "ExportDataRequest",
    "DateRangeParams",
    # Response Schemas
    "StockInfo",
    "IndexCompositionItem",
    "IndexCompositionResponse",
    "IndexPerformanceItem",
    "IndexPerformanceResponse",
    "CompositionChangeItem",
    "CompositionChangesResponse",
    "BuildIndexResponse",
    "ExportDataResponse",
    "HealthCheckResponse",
    "ErrorResponse",
    # Domain Models
    "Stock",
    "DailyStockData",
    "IndexConstituent",
    "IndexPerformance",
    "CompositionChange",
    "IndexSnapshot",
]