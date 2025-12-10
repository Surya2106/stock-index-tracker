"""
Database Management Module

This module handles all database operations using DuckDB.
Follows the Single Responsibility Principle - handles only database concerns.
Uses connection pooling pattern for efficient resource management.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Generator

import duckdb
from loguru import logger

from config.settings import get_settings
from src.core.exceptions import DatabaseError


class DatabaseManager:
    """
    Manages DuckDB database connections and schema initialization.

    This class implements the Singleton pattern to ensure only one
    database manager instance exists throughout the application lifecycle.

    Attributes:
        db_path: Path to the DuckDB database file
        _local: Thread-local storage for connections
    """

    _instance: "DatabaseManager | None" = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls, db_path: str | None = None) -> "DatabaseManager":
        """Implement Singleton pattern with thread safety."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self, db_path: str | None = None):
        """
        Initialize the database manager.

        Args:
            db_path: Optional path to the database file.
                    Uses settings if not provided.
        """
        if self._initialized:
            return

        settings = get_settings()
        self.db_path = db_path or settings.database_path
        self._local = threading.local()
        self._initialized = True

        # Ensure data directory exists
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        # Initialize schema on first connection
        self._init_schema()
        logger.info(f"Database initialized at {self.db_path}")

    def _get_connection(self) -> duckdb.DuckDBPyConnection:
        """
        Get a thread-local database connection.

        Returns:
            DuckDB connection for the current thread
        """
        if not hasattr(self._local, "connection") or self._local.connection is None:
            try:
                self._local.connection = duckdb.connect(self.db_path)
            except Exception as e:
                raise DatabaseError(
                    message=f"Failed to connect to database: {str(e)}",
                    operation="connect"
                )
        return self._local.connection

    @contextmanager
    def get_connection(self) -> Generator[duckdb.DuckDBPyConnection, None, None]:
        """
        Context manager for database connections.

        Yields:
            DuckDB connection

        Example:
            with db_manager.get_connection() as conn:
                result = conn.execute("SELECT * FROM stocks").fetchall()
        """
        conn = self._get_connection()
        try:
            yield conn
        except duckdb.Error as e:
            raise DatabaseError(
                message=f"Database operation failed: {str(e)}",
                operation="query"
            )

    def execute(self, query: str, params: tuple | list | None = None) -> list[tuple]:
        """
        Execute a query and return results.

        Args:
            query: SQL query to execute
            params: Optional query parameters

        Returns:
            List of tuples containing query results
        """
        with self.get_connection() as conn:
            try:
                if params:
                    result = conn.execute(query, params).fetchall()
                else:
                    result = conn.execute(query).fetchall()
                return result
            except duckdb.Error as e:
                raise DatabaseError(
                    message=f"Query execution failed: {str(e)}",
                    operation="execute",
                    details={"query": query[:200]}  # Truncate for logging
                )

    def execute_many(self, query: str, params_list: list[tuple | list]) -> None:
        """
        Execute a query multiple times with different parameters.

        Args:
            query: SQL query to execute
            params_list: List of parameter tuples
        """
        with self.get_connection() as conn:
            try:
                conn.executemany(query, params_list)
            except duckdb.Error as e:
                raise DatabaseError(
                    message=f"Batch execution failed: {str(e)}",
                    operation="execute_many"
                )

    def execute_script(self, script: str) -> None:
        """
        Execute multiple SQL statements.

        Args:
            script: SQL script with multiple statements
        """
        with self.get_connection() as conn:
            try:
                conn.execute(script)
            except duckdb.Error as e:
                raise DatabaseError(
                    message=f"Script execution failed: {str(e)}",
                    operation="execute_script"
                )

    def fetch_df(self, query: str, params: tuple | list | None = None) -> Any:
        """
        Execute a query and return results as a Polars DataFrame.

        Args:
            query: SQL query to execute
            params: Optional query parameters

        Returns:
            Polars DataFrame with query results
        """
        with self.get_connection() as conn:
            try:
                if params:
                    return conn.execute(query, params).pl()
                return conn.execute(query).pl()
            except duckdb.Error as e:
                raise DatabaseError(
                    message=f"DataFrame fetch failed: {str(e)}",
                    operation="fetch_df"
                )

    def _init_schema(self) -> None:
        """
        Initialize database schema with required tables.

        Tables:
            - stock_metadata: Stock symbols and company information
            - daily_stock_data: Daily price and market cap data
            - index_compositions: Daily index constituent lists
            - index_performance: Daily index returns and cumulative returns
        """
        schema_sql = """
        -- Stock Metadata Table
        -- Stores basic information about each stock
        CREATE TABLE IF NOT EXISTS stock_metadata (
            symbol VARCHAR PRIMARY KEY,
            company_name VARCHAR,
            sector VARCHAR,
            industry VARCHAR,
            exchange VARCHAR,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Daily Stock Data Table
        -- Stores daily price and market cap information
        CREATE TABLE IF NOT EXISTS daily_stock_data (
            symbol VARCHAR NOT NULL,
            date DATE NOT NULL,
            open_price DOUBLE,
            high_price DOUBLE,
            low_price DOUBLE,
            close_price DOUBLE NOT NULL,
            adjusted_close DOUBLE,
            volume BIGINT,
            market_cap DOUBLE NOT NULL,
            shares_outstanding BIGINT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, date)
        );

        -- Index Compositions Table
        -- Stores daily index constituent information
        CREATE TABLE IF NOT EXISTS index_compositions (
            date DATE NOT NULL,
            symbol VARCHAR NOT NULL,
            market_cap DOUBLE NOT NULL,
            market_cap_rank INTEGER NOT NULL,
            weight DOUBLE NOT NULL,  -- Equal weight = 1/index_size
            close_price DOUBLE NOT NULL,
            notional_value DOUBLE,  -- For tracking notional exposure
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (date, symbol)
        );

        -- Index Performance Table
        -- Stores daily index-level performance metrics
        CREATE TABLE IF NOT EXISTS index_performance (
            date DATE PRIMARY KEY,
            index_value DOUBLE NOT NULL,  -- Index level (starts at 100)
            daily_return DOUBLE,  -- Daily percentage return
            cumulative_return DOUBLE,  -- Cumulative return from inception
            total_market_cap DOUBLE,  -- Sum of top 100 market caps
            num_constituents INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Composition Changes Table
        -- Tracks stocks entering and exiting the index
        CREATE TABLE IF NOT EXISTS composition_changes (
            date DATE NOT NULL,
            symbol VARCHAR NOT NULL,
            change_type VARCHAR NOT NULL,  -- 'ENTERED' or 'EXITED'
            previous_rank INTEGER,
            new_rank INTEGER,
            market_cap DOUBLE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (date, symbol, change_type)
        );

        -- Create indexes for performance optimization
        CREATE INDEX IF NOT EXISTS idx_daily_stock_date
            ON daily_stock_data(date);
        CREATE INDEX IF NOT EXISTS idx_index_comp_date
            ON index_compositions(date);
        CREATE INDEX IF NOT EXISTS idx_comp_changes_date
            ON composition_changes(date);
        """

        try:
            self.execute_script(schema_sql)
            logger.info("Database schema initialized successfully")
        except DatabaseError as e:
            logger.error(f"Schema initialization failed: {e}")
            raise

    def get_table_info(self, table_name: str) -> list[dict[str, Any]]:
        """
        Get column information for a table.

        Args:
            table_name: Name of the table

        Returns:
            List of column information dictionaries
        """
        query = f"PRAGMA table_info('{table_name}')"
        results = self.execute(query)
        return [
            {
                "cid": row[0],
                "name": row[1],
                "type": row[2],
                "notnull": row[3],
                "default": row[4],
                "pk": row[5]
            }
            for row in results
        ]

    def table_exists(self, table_name: str) -> bool:
        """Check if a table exists in the database."""
        query = """
            SELECT COUNT(*) 
            FROM information_schema.tables 
            WHERE table_name = ?
        """
        result = self.execute(query, (table_name,))
        return result[0][0] > 0

    def get_row_count(self, table_name: str) -> int:
        """Get the number of rows in a table."""
        query = f"SELECT COUNT(*) FROM {table_name}"
        result = self.execute(query)
        return result[0][0]

    def close(self) -> None:
        """Close the database connection for the current thread."""
        if hasattr(self._local, "connection") and self._local.connection:
            self._local.connection.close()
            self._local.connection = None
            logger.debug("Database connection closed")

    def close_all(self) -> None:
        """Close all connections and reset the singleton."""
        self.close()
        DatabaseManager._instance = None
        logger.info("All database connections closed")


@lru_cache
def get_db_manager() -> DatabaseManager:
    """
    Get the singleton database manager instance.

    Returns:
        DatabaseManager: The singleton instance
    """
    return DatabaseManager()


def get_db_dependency() -> DatabaseManager:
    """FastAPI dependency injection function."""
    return get_db_manager()