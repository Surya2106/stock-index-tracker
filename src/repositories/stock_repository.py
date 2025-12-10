"""
Stock Repository Implementation

Concrete implementation of IStockRepository using DuckDB.
Handles all database operations for stock metadata and daily data.

All SQL queries are centralized in this module for maintainability.
"""
from __future__ import annotations

from datetime import date
from typing import Sequence

from loguru import logger

from src.core.database import DatabaseManager, get_db_manager
from src.core.exceptions import DatabaseError, DataNotFoundError
from src.models.domain import Stock, DailyStockData
from src.repositories.interfaces import IStockRepository


class StockRepository(IStockRepository):
    """
    DuckDB implementation of stock repository.

    Provides CRUD operations for stock metadata and daily price data.
    Uses parameterized queries to prevent SQL injection.

    Attributes:
        db: DatabaseManager instance
    """

    def __init__(self, db_manager: DatabaseManager | None = None):
        """
        Initialize repository with database manager.

        Args:
            db_manager: Optional DatabaseManager instance.
                       Uses singleton if not provided.
        """
        self.db = db_manager or get_db_manager()

    # =========================================================================
    # Stock Metadata Operations
    # =========================================================================

    def save_stock_metadata(self, stock: Stock) -> None:
        """Save or update stock metadata using upsert."""
        query = """
            INSERT INTO stock_metadata (
                symbol, company_name, sector, industry, exchange
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (symbol) DO UPDATE SET
                company_name = EXCLUDED.company_name,
                sector = EXCLUDED.sector,
                industry = EXCLUDED.industry,
                exchange = EXCLUDED.exchange
        """
        try:
            self.db.execute(query, (
                stock.symbol,
                stock.company_name,
                stock.sector,
                stock.industry,
                stock.exchange
            ))
            logger.debug(f"Saved metadata for {stock.symbol}")
        except DatabaseError as e:
            logger.error(f"Failed to save metadata for {stock.symbol}: {e}")
            raise

    def save_stock_metadata_batch(self, stocks: Sequence[Stock]) -> int:
        """Save multiple stock metadata records in batch."""
        if not stocks:
            return 0

        query = """
            INSERT INTO stock_metadata (
                symbol, company_name, sector, industry, exchange
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (symbol) DO UPDATE SET
                company_name = EXCLUDED.company_name,
                sector = EXCLUDED.sector,
                industry = EXCLUDED.industry,
                exchange = EXCLUDED.exchange
        """

        params = [
            (s.symbol, s.company_name, s.sector, s.industry, s.exchange)
            for s in stocks
        ]

        try:
            self.db.execute_many(query, params)
            logger.info(f"Saved metadata for {len(stocks)} stocks")
            return len(stocks)
        except DatabaseError as e:
            logger.error(f"Batch metadata save failed: {e}")
            raise

    def get_stock_metadata(self, symbol: str) -> Stock | None:
        """Get stock metadata by symbol."""
        query = """
            SELECT symbol, company_name, sector, industry, exchange,
                   created_at, updated_at
            FROM stock_metadata
            WHERE symbol = ?
        """

        try:
            results = self.db.execute(query, (symbol.upper(),))
            if not results:
                return None

            row = results[0]
            return Stock(
                symbol=row[0],
                company_name=row[1],
                sector=row[2],
                industry=row[3],
                exchange=row[4],
                created_at=row[5],
                updated_at=row[6]
            )
        except DatabaseError as e:
            logger.error(f"Failed to get metadata for {symbol}: {e}")
            raise

    def get_all_stock_symbols(self) -> list[str]:
        """Get all stock symbols in the database."""
        query = "SELECT symbol FROM stock_metadata ORDER BY symbol"

        try:
            results = self.db.execute(query)
            return [row[0] for row in results]
        except DatabaseError as e:
            logger.error(f"Failed to get stock symbols: {e}")
            raise

    def get_stock_metadata_batch(self, symbols: Sequence[str]) -> dict[str, Stock]:
        """Get metadata for multiple symbols."""
        if not symbols:
            return {}

        placeholders = ",".join(["?" for _ in symbols])
        query = f"""
            SELECT symbol, company_name, sector, industry, exchange,
                   created_at, updated_at
            FROM stock_metadata
            WHERE symbol IN ({placeholders})
        """

        try:
            results = self.db.execute(query, tuple(s.upper() for s in symbols))
            return {
                row[0]: Stock(
                    symbol=row[0],
                    company_name=row[1],
                    sector=row[2],
                    industry=row[3],
                    exchange=row[4],
                    created_at=row[5],
                    updated_at=row[6]
                )
                for row in results
            }
        except DatabaseError as e:
            logger.error(f"Failed to get metadata batch: {e}")
            raise

    # =========================================================================
    # Daily Stock Data Operations
    # =========================================================================

    def save_daily_data(self, data: DailyStockData) -> None:
        """Save daily stock data using upsert."""
        query = """
            INSERT INTO daily_stock_data (
                symbol, date, open_price, high_price, low_price,
                close_price, adjusted_close, volume, market_cap,
                shares_outstanding
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (symbol, date) DO UPDATE SET
                open_price = EXCLUDED.open_price,
                high_price = EXCLUDED.high_price,
                low_price = EXCLUDED.low_price,
                close_price = EXCLUDED.close_price,
                adjusted_close = EXCLUDED.adjusted_close,
                volume = EXCLUDED.volume,
                market_cap = EXCLUDED.market_cap,
                shares_outstanding = EXCLUDED.shares_outstanding
        """

        try:
            self.db.execute(query, (
                data.symbol,
                data.date,
                data.open_price,
                data.high_price,
                data.low_price,
                data.close_price,
                data.adjusted_close,
                data.volume,
                data.market_cap,
                data.shares_outstanding
            ))
            logger.debug(f"Saved daily data for {data.symbol} on {data.date}")
        except DatabaseError as e:
            logger.error(f"Failed to save daily data for {data.symbol}: {e}")
            raise

    def save_daily_data_batch(self, data_list: Sequence[DailyStockData]) -> int:
        """Save multiple daily stock data records in batch."""
        if not data_list:
            return 0

        query = """
            INSERT INTO daily_stock_data (
                symbol, date, open_price, high_price, low_price,
                close_price, adjusted_close, volume, market_cap,
                shares_outstanding
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (symbol, date) DO UPDATE SET
                open_price = EXCLUDED.open_price,
                high_price = EXCLUDED.high_price,
                low_price = EXCLUDED.low_price,
                close_price = EXCLUDED.close_price,
                adjusted_close = EXCLUDED.adjusted_close,
                volume = EXCLUDED.volume,
                market_cap = EXCLUDED.market_cap,
                shares_outstanding = EXCLUDED.shares_outstanding
        """

        params = [
            (
                d.symbol, d.date, d.open_price, d.high_price, d.low_price,
                d.close_price, d.adjusted_close, d.volume, d.market_cap,
                d.shares_outstanding
            )
            for d in data_list
        ]

        try:
            self.db.execute_many(query, params)
            logger.info(f"Saved daily data for {len(data_list)} records")
            return len(data_list)
        except DatabaseError as e:
            logger.error(f"Batch daily data save failed: {e}")
            raise

    def get_daily_data(self, symbol: str, target_date: date) -> DailyStockData | None:
        """Get daily data for a stock on a specific date."""
        query = """
            SELECT symbol, date, open_price, high_price, low_price,
                   close_price, adjusted_close, volume, market_cap,
                   shares_outstanding
            FROM daily_stock_data
            WHERE symbol = ? AND date = ?
        """

        try:
            results = self.db.execute(query, (symbol.upper(), target_date))
            if not results:
                return None

            row = results[0]
            return DailyStockData(
                symbol=row[0],
                date=row[1],
                open_price=row[2],
                high_price=row[3],
                low_price=row[4],
                close_price=row[5],
                adjusted_close=row[6],
                volume=row[7],
                market_cap=row[8],
                shares_outstanding=row[9]
            )
        except DatabaseError as e:
            logger.error(f"Failed to get daily data for {symbol} on {target_date}: {e}")
            raise

    def get_daily_data_range(
            self,
            symbol: str,
            start_date: date,
            end_date: date
    ) -> list[DailyStockData]:
        """Get daily data for a stock within a date range."""
        query = """
            SELECT symbol, date, open_price, high_price, low_price,
                   close_price, adjusted_close, volume, market_cap,
                   shares_outstanding
            FROM daily_stock_data
            WHERE symbol = ? AND date BETWEEN ? AND ?
            ORDER BY date
        """

        try:
            results = self.db.execute(query, (symbol.upper(), start_date, end_date))
            return [
                DailyStockData(
                    symbol=row[0],
                    date=row[1],
                    open_price=row[2],
                    high_price=row[3],
                    low_price=row[4],
                    close_price=row[5],
                    adjusted_close=row[6],
                    volume=row[7],
                    market_cap=row[8],
                    shares_outstanding=row[9]
                )
                for row in results
            ]
        except DatabaseError as e:
            logger.error(f"Failed to get daily data range for {symbol}: {e}")
            raise

    def get_all_stocks_for_date(self, target_date: date) -> list[DailyStockData]:
        """Get daily data for all stocks on a specific date."""
        query = """
            SELECT d.symbol, d.date, d.open_price, d.high_price, d.low_price,
                   d.close_price, d.adjusted_close, d.volume, d.market_cap,
                   d.shares_outstanding
            FROM daily_stock_data d
            WHERE d.date = ?
            ORDER BY d.market_cap DESC
        """

        try:
            results = self.db.execute(query, (target_date,))
            return [
                DailyStockData(
                    symbol=row[0],
                    date=row[1],
                    open_price=row[2],
                    high_price=row[3],
                    low_price=row[4],
                    close_price=row[5],
                    adjusted_close=row[6],
                    volume=row[7],
                    market_cap=row[8],
                    shares_outstanding=row[9]
                )
                for row in results
            ]
        except DatabaseError as e:
            logger.error(f"Failed to get all stocks for {target_date}: {e}")
            raise

    def get_top_stocks_by_market_cap(
            self,
            target_date: date,
            limit: int = 100
    ) -> list[DailyStockData]:
        """Get top N stocks by market cap for a specific date."""
        query = """
            SELECT d.symbol, d.date, d.open_price, d.high_price, d.low_price,
                   d.close_price, d.adjusted_close, d.volume, d.market_cap,
                   d.shares_outstanding
            FROM daily_stock_data d
            WHERE d.date = ?
                AND d.market_cap IS NOT NULL
                AND d.market_cap > 0
            ORDER BY d.market_cap DESC
            LIMIT ?
        """

        try:
            results = self.db.execute(query, (target_date, limit))
            stocks = [
                DailyStockData(
                    symbol=row[0],
                    date=row[1],
                    open_price=row[2],
                    high_price=row[3],
                    low_price=row[4],
                    close_price=row[5],
                    adjusted_close=row[6],
                    volume=row[7],
                    market_cap=row[8],
                    shares_outstanding=row[9]
                )
                for row in results
            ]
            logger.debug(f"Retrieved top {len(stocks)} stocks by market cap for {target_date}")
            return stocks
        except DatabaseError as e:
            logger.error(f"Failed to get top stocks for {target_date}: {e}")
            raise

    def get_available_dates(self) -> list[date]:
        """Get all dates with available stock data."""
        query = """
            SELECT DISTINCT date
            FROM daily_stock_data
            ORDER BY date
        """

        try:
            results = self.db.execute(query)
            return [row[0] for row in results]
        except DatabaseError as e:
            logger.error(f"Failed to get available dates: {e}")
            raise

    def get_date_range(self) -> tuple[date, date] | None:
        """Get the date range of available data."""
        query = """
            SELECT MIN(date), MAX(date)
            FROM daily_stock_data
        """

        try:
            results = self.db.execute(query)
            if not results or results[0][0] is None:
                return None
            return (results[0][0], results[0][1])
        except DatabaseError as e:
            logger.error(f"Failed to get date range: {e}")
            raise

    def count_stocks_for_date(self, target_date: date) -> int:
        """Count stocks with data for a specific date."""
        query = """
            SELECT COUNT(DISTINCT symbol)
            FROM daily_stock_data
            WHERE date = ?
        """

        try:
            results = self.db.execute(query, (target_date,))
            return results[0][0] if results else 0
        except DatabaseError as e:
            logger.error(f"Failed to count stocks for {target_date}: {e}")
            raise

    # =========================================================================
    # Additional Utility Methods
    # =========================================================================

    def get_stocks_with_data_in_range(
            self,
            start_date: date,
            end_date: date,
            min_days: int | None = None
    ) -> list[str]:
        """
        Get symbols that have data within the date range.

        Args:
            start_date: Start date
            end_date: End date
            min_days: Minimum number of days required (optional)

        Returns:
            List of symbols
        """
        if min_days:
            query = """
                SELECT symbol
                FROM daily_stock_data
                WHERE date BETWEEN ? AND ?
                GROUP BY symbol
                HAVING COUNT(DISTINCT date) >= ?
                ORDER BY symbol
            """
            params = (start_date, end_date, min_days)
        else:
            query = """
                SELECT DISTINCT symbol
                FROM daily_stock_data
                WHERE date BETWEEN ? AND ?
                ORDER BY symbol
            """
            params = (start_date, end_date)

        try:
            results = self.db.execute(query, params)
            return [row[0] for row in results]
        except DatabaseError as e:
            logger.error(f"Failed to get stocks with data in range: {e}")
            raise

    def get_price_changes(
            self,
            symbols: Sequence[str],
            from_date: date,
            to_date: date
    ) -> dict[str, dict]:
        """
        Calculate price changes for symbols between two dates.

        Args:
            symbols: List of symbols
            from_date: Start date
            to_date: End date

        Returns:
            Dictionary mapping symbol to price change info
        """
        if not symbols:
            return {}

        placeholders = ",".join(["?" for _ in symbols])
        query = f"""
            WITH prices AS (
                SELECT symbol, date, close_price
                FROM daily_stock_data
                WHERE symbol IN ({placeholders})
                    AND date IN (?, ?)
            )
            SELECT 
                p1.symbol,
                p1.close_price as from_price,
                p2.close_price as to_price,
                (p2.close_price - p1.close_price) / p1.close_price as return_pct
            FROM prices p1
            JOIN prices p2 ON p1.symbol = p2.symbol
            WHERE p1.date = ? AND p2.date = ?
        """

        params = tuple(s.upper() for s in symbols) + (from_date, to_date, from_date, to_date)

        try:
            results = self.db.execute(query, params)
            return {
                row[0]: {
                    "from_price": row[1],
                    "to_price": row[2],
                    "return_pct": row[3]
                }
                for row in results
            }
        except DatabaseError as e:
            logger.error(f"Failed to get price changes: {e}")
            raise