"""
Repositories Module

Implements the Repository Pattern for data access.
Provides abstraction over database operations for stocks and index data.

Key Components:
- Interfaces (Abstract Base Classes) define contracts
- Concrete implementations handle DuckDB operations
- All SQL queries are centralized here
"""

from src.repositories.interfaces import (
    IStockRepository,
    IIndexRepository,
)
from src.repositories.stock_repository import StockRepository
from src.repositories.index_repository import IndexRepository

__all__ = [
    # Interfaces
    "IStockRepository",
    "IIndexRepository",
    # Implementations
    "StockRepository",
    "IndexRepository",
]