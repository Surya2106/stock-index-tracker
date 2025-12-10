"""
Services Module

Contains business logic services for the Stock Index Tracker.

Services follow the Single Responsibility Principle:
- IndexBuilderService: Constructs equal-weighted index
- IndexRetrievalService: Retrieves performance and composition data
- CompositionService: Tracks and analyzes composition changes
- ExportService: Exports data to Excel format

All services depend on repository interfaces (Dependency Inversion Principle),
enabling easy testing and swapping of implementations.
"""

from src.services.interfaces import (
    IIndexBuilderService,
    IIndexRetrievalService,
    ICompositionService,
    IExportService,
)
from src.services.index_builder_service import IndexBuilderService
from src.services.index_retrieval_service import IndexRetrievalService
from src.services.composition_service import CompositionService
from src.services.export_service import ExportService

__all__ = [
    # Interfaces
    "IIndexBuilderService",
    "IIndexRetrievalService",
    "ICompositionService",
    "IExportService",
    # Implementations
    "IndexBuilderService",
    "IndexRetrievalService",
    "CompositionService",
    "ExportService",
]