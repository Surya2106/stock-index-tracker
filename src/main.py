"""
Stock Index Tracker - Main Application

FastAPI application for tracking and managing a custom equal-weighted
stock index comprising the top 100 US stocks by daily market capitalization.

Author: Stock Index Tracker Team
Version: 1.0.0
"""

import sys
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

from config.settings import get_settings
from src.core.database import get_db_manager
from src.core.cache import get_cache_manager
from src.core.exceptions import StockIndexError
from src.api.routes.index_routes import router as index_router
from src.api.routes.export_routes import router as export_router
from src.models.schemas import HealthCheckResponse


# =============================================================================
# Logging Configuration
# =============================================================================

def configure_logging() -> None:
    """Configure loguru for the application."""
    settings = get_settings()

    # Remove default handler
    logger.remove()

    # Console handler
    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )

    logger.add(
        sys.stderr,
        format=log_format,
        level="DEBUG" if settings.debug else "INFO",
        colorize=True
    )

    # File handler for production
    if settings.is_production:
        logger.add(
            "logs/app_{time:YYYY-MM-DD}.log",
            format=log_format,
            level="INFO",
            rotation="1 day",
            retention="30 days",
            compression="gz"
        )


# =============================================================================
# Application Lifespan
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.

    Handles startup and shutdown events:
    - Startup: Initialize database, cache, logging
    - Shutdown: Clean up resources
    """
    # Startup
    configure_logging()
    settings = get_settings()

    logger.info("=" * 60)
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    logger.info(f"Environment: {settings.environment}")
    logger.info("=" * 60)

    # Initialize database
    try:
        db_manager = get_db_manager()
        logger.info(f"Database initialized: {db_manager.db_path}")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        raise

    # Initialize cache
    try:
        cache_manager = get_cache_manager()
        if cache_manager.is_connected:
            logger.info(f"Cache connected: {settings.redis_host}:{settings.redis_port}")
        else:
            logger.warning("Cache not connected - running without caching")
    except Exception as e:
        logger.warning(f"Cache initialization failed: {e}")

    # Ensure export directory exists
    export_dir = Path(settings.export_dir)
    export_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Export directory: {export_dir.absolute()}")

    logger.info("Application startup complete")

    yield

    # Shutdown
    logger.info("Shutting down application...")

    try:
        cache_manager = get_cache_manager()
        cache_manager.close()
    except Exception:
        pass

    try:
        db_manager = get_db_manager()
        db_manager.close()
    except Exception:
        pass

    logger.info("Application shutdown complete")


# =============================================================================
# Create FastAPI Application
# =============================================================================

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="""
## Stock Index Tracker API

A backend service that tracks and manages a custom equal-weighted stock index
comprising the top 100 US stocks by daily market capitalization.

### Features

- **Index Construction**: Build equal-weighted index dynamically at runtime
- **Performance Tracking**: Daily and cumulative returns with caching
- **Composition Analysis**: Track index constituents and changes
- **Data Export**: Export all data to well-formatted Excel files

### Getting Started

1. **Run Data Ingestion**: First, run the ingestion job to fetch stock data
   ```bash
   python -m scripts.run_ingestion --days 30
   ```

2. **Build Index**: Use POST /build-index to construct the index

3. **Query Data**: Use GET endpoints to retrieve performance and composition

### Equal-Weighted Index

In an equal-weighted index:
- Each stock has the same weight (1/100 = 1%)
- Weights are rebalanced daily
- Index return = simple average of constituent returns
""",
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)

# =============================================================================
# Middleware
# =============================================================================

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests."""
    start_time = datetime.now()

    response = await call_next(request)

    duration = (datetime.now() - start_time).total_seconds()

    logger.info(
        f"{request.method} {request.url.path} - "
        f"Status: {response.status_code} - "
        f"Duration: {duration:.3f}s"
    )

    return response


# =============================================================================
# Exception Handlers
# =============================================================================

@app.exception_handler(StockIndexError)
async def stock_index_error_handler(request: Request, exc: StockIndexError):
    """Handle all StockIndexError exceptions."""
    logger.error(f"StockIndexError: {exc.message}")

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=exc.to_dict()
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions."""
    logger.exception(f"Unhandled exception: {exc}")

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred",
            "details": {"type": type(exc).__name__}
        }
    )


# =============================================================================
# Include Routers
# =============================================================================

app.include_router(index_router, prefix="")
app.include_router(export_router, prefix="")


# =============================================================================
# Health Check Endpoint
# =============================================================================

@app.get(
    "/health",
    response_model=HealthCheckResponse,
    tags=["System"],
    summary="Health Check",
    description="Check the health status of the API and its dependencies."
)
async def health_check() -> HealthCheckResponse:
    """
    Health check endpoint.

    Checks:
    - Database connectivity
    - Cache connectivity

    Returns:
        HealthCheckResponse with status of all components
    """
    db_status = "disconnected"
    cache_status = "disconnected"
    overall_status = "healthy"

    # Check database
    try:
        db_manager = get_db_manager()
        db_manager.execute("SELECT 1")
        db_status = "connected"
    except Exception as e:
        logger.warning(f"Database health check failed: {e}")
        overall_status = "degraded"

    # Check cache
    try:
        cache_manager = get_cache_manager()
        if cache_manager.is_connected:
            cache_status = "connected"
        else:
            overall_status = "degraded"
    except Exception as e:
        logger.warning(f"Cache health check failed: {e}")
        overall_status = "degraded"

    # If database is down, mark as unhealthy
    if db_status == "disconnected":
        overall_status = "unhealthy"

    return HealthCheckResponse(
        status=overall_status,
        database=db_status,
        cache=cache_status,
        timestamp=datetime.utcnow(),
        version=settings.app_version
    )


# =============================================================================
# Root Endpoint
# =============================================================================

@app.get(
    "/",
    tags=["System"],
    summary="API Root",
    description="Get basic API information."
)
async def root() -> dict:
    """
    Root endpoint with API information.

    Returns:
        Basic API information and useful links
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "Equal-weighted stock index tracker API",
        "documentation": {
            "swagger": "/docs",
            "redoc": "/redoc",
            "openapi": "/openapi.json"
        },
        "endpoints": {
            "health": "/health",
            "build_index": "POST /build-index",
            "performance": "GET /index-performance",
            "composition": "GET /index-composition",
            "changes": "GET /composition-changes",
            "export": "POST /export-data"
        }
    }


# =============================================================================
# Data Status Endpoint
# =============================================================================

@app.get(
    "/data-status",
    tags=["System"],
    summary="Data Status",
    description="Get information about available data."
)
async def data_status() -> dict:
    """
    Get status of available data.

    Returns:
        Information about stock data and index data availability
    """
    from src.repositories.stock_repository import StockRepository
    from src.repositories.index_repository import IndexRepository

    stock_repo = StockRepository()
    index_repo = IndexRepository()

    result = {
        "stock_data": {
            "available": False,
            "date_range": None,
            "symbols_count": 0
        },
        "index_data": {
            "available": False,
            "date_range": None
        }
    }

    # Check stock data
    try:
        stock_date_range = stock_repo.get_date_range()
        if stock_date_range:
            result["stock_data"]["available"] = True
            result["stock_data"]["date_range"] = {
                "min": stock_date_range[0].isoformat(),
                "max": stock_date_range[1].isoformat()
            }
            result["stock_data"]["symbols_count"] = len(stock_repo.get_all_stock_symbols())
    except Exception as e:
        logger.warning(f"Error checking stock data: {e}")

    # Check index data
    try:
        index_date_range = index_repo.get_index_date_range()
        if index_date_range:
            result["index_data"]["available"] = True
            result["index_data"]["date_range"] = {
                "min": index_date_range[0].isoformat(),
                "max": index_date_range[1].isoformat()
            }
    except Exception as e:
        logger.warning(f"Error checking index data: {e}")

    return result


# =============================================================================
# Run Application
# =============================================================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level="debug" if settings.debug else "info"
    )