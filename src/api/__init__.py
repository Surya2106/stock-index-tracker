"""
API Module

Contains FastAPI routes and dependencies for the Stock Index Tracker.

Endpoints:
- POST /build-index: Build the equal-weighted index
- GET /index-performance: Get performance data
- GET /index-composition: Get composition for a date
- GET /composition-changes: Get composition changes
- POST /export-data: Export data to Excel
- GET /health: Health check endpoint
"""

from src.api.dependencies import (
    get_index_builder_service,
    get_index_retrieval_service,
    get_composition_service,
    get_export_service,
)

__all__ = [
    "get_index_builder_service",
    "get_index_retrieval_service",
    "get_composition_service",
    "get_export_service",
]