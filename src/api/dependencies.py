"""
FastAPI Dependencies Module

Provides dependency injection for services, repositories, and other components.
Following the Dependency Inversion Principle - routes depend on abstractions.

Usage in routes:
    @router.get("/endpoint")
    async def endpoint(
        service: IndexBuilderService = Depends(get_index_builder_service)
    ):
        ...
"""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from config.settings import Settings, get_settings
from src.core.database import DatabaseManager, get_db_manager
from src.core.cache import CacheManager, get_cache_manager
from src.repositories.stock_repository import StockRepository
from src.repositories.index_repository import IndexRepository
from src.services.index_builder_service import IndexBuilderService
from src.services.index_retrieval_service import IndexRetrievalService
from src.services.composition_service import CompositionService
from src.services.export_service import ExportService


# =============================================================================
# Settings Dependencies
# =============================================================================

def get_settings_dep() -> Settings:
    """Get application settings."""
    return get_settings()


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]


# =============================================================================
# Infrastructure Dependencies
# =============================================================================

def get_database() -> DatabaseManager:
    """Get database manager instance."""
    return get_db_manager()


def get_cache() -> CacheManager:
    """Get cache manager instance."""
    return get_cache_manager()


DatabaseDep = Annotated[DatabaseManager, Depends(get_database)]
CacheDep = Annotated[CacheManager, Depends(get_cache)]


# =============================================================================
# Repository Dependencies
# =============================================================================

@lru_cache
def get_stock_repository() -> StockRepository:
    """Get stock repository instance."""
    return StockRepository()


@lru_cache
def get_index_repository() -> IndexRepository:
    """Get index repository instance."""
    return IndexRepository()


StockRepoDep = Annotated[StockRepository, Depends(get_stock_repository)]
IndexRepoDep = Annotated[IndexRepository, Depends(get_index_repository)]


# =============================================================================
# Service Dependencies
# =============================================================================

def get_index_builder_service(
        stock_repo: StockRepoDep,
        index_repo: IndexRepoDep,
        cache: CacheDep
) -> IndexBuilderService:
    """
    Get index builder service with dependencies.

    Args:
        stock_repo: Stock repository
        index_repo: Index repository
        cache: Cache manager

    Returns:
        Configured IndexBuilderService
    """
    return IndexBuilderService(
        stock_repo=stock_repo,
        index_repo=index_repo,
        cache=cache
    )


def get_index_retrieval_service(
        stock_repo: StockRepoDep,
        index_repo: IndexRepoDep,
        cache: CacheDep
) -> IndexRetrievalService:
    """
    Get index retrieval service with dependencies.

    Args:
        stock_repo: Stock repository
        index_repo: Index repository
        cache: Cache manager

    Returns:
        Configured IndexRetrievalService
    """
    return IndexRetrievalService(
        stock_repo=stock_repo,
        index_repo=index_repo,
        cache=cache
    )


def get_composition_service(
        stock_repo: StockRepoDep,
        index_repo: IndexRepoDep,
        cache: CacheDep
) -> CompositionService:
    """
    Get composition service with dependencies.

    Args:
        stock_repo: Stock repository
        index_repo: Index repository
        cache: Cache manager

    Returns:
        Configured CompositionService
    """
    return CompositionService(
        stock_repo=stock_repo,
        index_repo=index_repo,
        cache=cache
    )


def get_export_service(
        index_repo: IndexRepoDep
) -> ExportService:
    """
    Get export service with dependencies.

    Args:
        index_repo: Index repository

    Returns:
        Configured ExportService
    """
    return ExportService(index_repo=index_repo)


# Typed dependencies for cleaner route signatures
IndexBuilderDep = Annotated[IndexBuilderService, Depends(get_index_builder_service)]
IndexRetrievalDep = Annotated[IndexRetrievalService, Depends(get_index_retrieval_service)]
CompositionDep = Annotated[CompositionService, Depends(get_composition_service)]
ExportDep = Annotated[ExportService, Depends(get_export_service)]