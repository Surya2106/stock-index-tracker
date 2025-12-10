"""
Index Routes Module

Contains all routes related to index construction, retrieval, and composition.

Endpoints:
- POST /build-index: Build the equal-weighted index
- GET /index-performance: Get performance data
- GET /index-composition: Get composition for a date
- GET /composition-changes: Get composition changes
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, HTTPException, status
from loguru import logger

from src.api.dependencies import (
    IndexBuilderDep,
    IndexRetrievalDep,
    CompositionDep,
    SettingsDep,
)
from src.core.exceptions import (
    DataNotFoundError,
    IndexBuildError,
    ValidationError,
    StockIndexError,
)
from src.models.schemas import (
    BuildIndexRequest,
    BuildIndexResponse,
    IndexPerformanceResponse,
    IndexCompositionResponse,
    CompositionChangesResponse,
    ErrorResponse,
)

router = APIRouter(tags=["Index"])


# =============================================================================
# Build Index Endpoint
# =============================================================================

@router.post(
    "/build-index",
    response_model=BuildIndexResponse,
    status_code=status.HTTP_200_OK,
    summary="Build Equal-Weighted Index",
    description="""
    Construct the equal-weighted index dynamically for the given dates.

    This endpoint:
    1. Selects top 100 stocks daily by market cap
    2. Assigns equal weights (1/100 = 1% each)
    3. Calculates daily and cumulative returns
    4. Persists compositions and performance
    5. Caches results in Redis

    **Important**: Index building happens at API runtime, not during data ingestion.
    Make sure to run the data ingestion job first.
    """,
    responses={
        200: {"description": "Index built successfully"},
        400: {"model": ErrorResponse, "description": "Invalid request"},
        404: {"model": ErrorResponse, "description": "No data available"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    }
)
async def build_index(
        request: BuildIndexRequest,
        service: IndexBuilderDep,
        settings: SettingsDep
) -> BuildIndexResponse:
    """
    Build the equal-weighted stock index for a date range.

    Args:
        request: Build request with start_date and optional end_date
        service: Index builder service
        settings: Application settings

    Returns:
        BuildIndexResponse with success status and metadata
    """
    logger.info(f"Build index request: {request.start_date} to {request.end_date}")

    try:
        response = service.build_index(
            start_date=request.start_date,
            end_date=request.end_date,
            index_size=settings.index_size
        )
        return response

    except DataNotFoundError as e:
        logger.warning(f"Data not found: {e.message}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.to_dict()
        )
    except IndexBuildError as e:
        logger.error(f"Index build error: {e.message}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.to_dict()
        )
    except StockIndexError as e:
        logger.error(f"Stock index error: {e.message}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=e.to_dict()
        )


# =============================================================================
# Index Performance Endpoint
# =============================================================================

@router.get(
    "/index-performance",
    response_model=IndexPerformanceResponse,
    summary="Get Index Performance",
    description="""
    Return daily returns and cumulative returns for the index.

    Results are cached in Redis for improved performance.
    """,
    responses={
        200: {"description": "Performance data retrieved"},
        400: {"model": ErrorResponse, "description": "Invalid date range"},
        404: {"model": ErrorResponse, "description": "No data found"},
    }
)
async def get_index_performance(
        service: IndexRetrievalDep,
        start_date: Annotated[
            date,
            Query(
                description="Start date (YYYY-MM-DD)",
                examples=["2024-01-01"]
            )
        ],
        end_date: Annotated[
            date,
            Query(
                description="End date (YYYY-MM-DD)",
                examples=["2024-01-31"]
            )
        ]
) -> IndexPerformanceResponse:
    """
    Get index performance for a date range.

    Args:
        service: Index retrieval service
        start_date: Start date
        end_date: End date

    Returns:
        IndexPerformanceResponse with daily performance data
    """
    logger.debug(f"Performance request: {start_date} to {end_date}")

    # Validate date range
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "VALIDATION_ERROR",
                "message": "start_date must be before or equal to end_date"
            }
        )

    try:
        return service.get_performance(start_date, end_date)

    except DataNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.to_dict()
        )
    except StockIndexError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=e.to_dict()
        )


# =============================================================================
# Index Composition Endpoint
# =============================================================================

@router.get(
    "/index-composition",
    response_model=IndexCompositionResponse,
    summary="Get Index Composition",
    description="""
    Return the 100-stock composition for a given date.

    Results include market cap, weight, and price for each constituent.
    Cached in Redis for improved performance.
    """,
    responses={
        200: {"description": "Composition data retrieved"},
        400: {"model": ErrorResponse, "description": "Invalid date"},
        404: {"model": ErrorResponse, "description": "No data found"},
    }
)
async def get_index_composition(
        service: IndexRetrievalDep,
        date: Annotated[
            date,
            Query(
                alias="date",
                description="Date for composition (YYYY-MM-DD)",
                examples=["2024-01-15"]
            )
        ]
) -> IndexCompositionResponse:
    """
    Get index composition for a specific date.

    Args:
        service: Index retrieval service
        date: Target date

    Returns:
        IndexCompositionResponse with constituent list
    """
    logger.debug(f"Composition request for date: {date}")

    try:
        return service.get_composition(date)

    except DataNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.to_dict()
        )
    except StockIndexError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=e.to_dict()
        )


# =============================================================================
# Composition Changes Endpoint
# =============================================================================

@router.get(
    "/composition-changes",
    response_model=CompositionChangesResponse,
    summary="Get Composition Changes",
    description="""
    List days when composition changed, with stocks that entered or exited.

    Returns all composition change events in the date range,
    including which stocks entered (joined top 100) or exited
    (fell out of top 100).

    Cached in Redis for improved performance.
    """,
    responses={
        200: {"description": "Changes data retrieved"},
        400: {"model": ErrorResponse, "description": "Invalid date range"},
    }
)
async def get_composition_changes(
        service: CompositionDep,
        start_date: Annotated[
            date,
            Query(
                description="Start date (YYYY-MM-DD)",
                examples=["2024-01-01"]
            )
        ],
        end_date: Annotated[
            date,
            Query(
                description="End date (YYYY-MM-DD)",
                examples=["2024-01-31"]
            )
        ]
) -> CompositionChangesResponse:
    """
    Get composition changes for a date range.

    Args:
        service: Composition service
        start_date: Start date
        end_date: End date

    Returns:
        CompositionChangesResponse with change events
    """
    logger.debug(f"Changes request: {start_date} to {end_date}")

    # Validate date range
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "VALIDATION_ERROR",
                "message": "start_date must be before or equal to end_date"
            }
        )

    try:
        return service.get_composition_changes(start_date, end_date)

    except StockIndexError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=e.to_dict()
        )


# =============================================================================
# Additional Utility Endpoints
# =============================================================================

@router.get(
    "/index-date-range",
    summary="Get Available Date Range",
    description="Get the date range for which index data is available.",
    responses={
        200: {"description": "Date range retrieved"},
        404: {"description": "No index data available"},
    }
)
async def get_index_date_range(
        service: IndexRetrievalDep
) -> dict:
    """
    Get the available date range for index data.

    Returns:
        Dictionary with min_date and max_date
    """
    date_range = service.get_available_date_range()

    if not date_range:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "DATA_NOT_FOUND",
                "message": "No index data available. Please build the index first."
            }
        )

    min_date, max_date = date_range
    return {
        "min_date": min_date.isoformat(),
        "max_date": max_date.isoformat(),
        "message": f"Index data available from {min_date} to {max_date}"
    }


@router.get(
    "/performance-summary",
    summary="Get Performance Summary",
    description="Get summary statistics for index performance.",
    responses={
        200: {"description": "Summary retrieved"},
        400: {"description": "Invalid date range"},
    }
)
async def get_performance_summary(
        service: IndexRetrievalDep,
        start_date: Annotated[
            date,
            Query(description="Start date (YYYY-MM-DD)")
        ],
        end_date: Annotated[
            date,
            Query(description="End date (YYYY-MM-DD)")
        ]
) -> dict:
    """
    Get summary statistics for index performance.

    Includes metrics like total return, volatility, best/worst days, etc.
    """
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "VALIDATION_ERROR",
                "message": "start_date must be before or equal to end_date"
            }
        )

    return service.get_performance_summary(start_date, end_date)


@router.get(
    "/turnover-statistics",
    summary="Get Turnover Statistics",
    description="Get index turnover statistics for the period.",
    responses={
        200: {"description": "Statistics retrieved"},
        400: {"description": "Invalid date range"},
    }
)
async def get_turnover_statistics(
        service: CompositionDep,
        start_date: Annotated[
            date,
            Query(description="Start date (YYYY-MM-DD)")
        ],
        end_date: Annotated[
            date,
            Query(description="End date (YYYY-MM-DD)")
        ]
) -> dict:
    """
    Get turnover statistics for the index.

    Includes metrics like total changes, turnover rate, frequent traders, etc.
    """
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "VALIDATION_ERROR",
                "message": "start_date must be before or equal to end_date"
            }
        )

    return service.get_turnover_statistics(start_date, end_date)


@router.get(
    "/constituent/{symbol}",
    summary="Get Constituent Details",
    description="Get details about a specific constituent's history in the index.",
    responses={
        200: {"description": "Details retrieved"},
        400: {"description": "Invalid parameters"},
    }
)
async def get_constituent_details(
        symbol: str,
        service: IndexRetrievalDep,
        start_date: Annotated[
            date,
            Query(description="Start date (YYYY-MM-DD)")
        ],
        end_date: Annotated[
            date,
            Query(description="End date (YYYY-MM-DD)")
        ]
) -> dict:
    """
    Get details about a specific stock's presence in the index.

    Args:
        symbol: Stock ticker symbol
        start_date: Start date
        end_date: End date

    Returns:
        Dictionary with constituent's history and statistics
    """
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "VALIDATION_ERROR",
                "message": "start_date must be before or equal to end_date"
            }
        )

    return service.get_constituent_details(symbol, start_date, end_date)