"""
Index Repository Implementation

Concrete implementation of IIndexRepository using DuckDB.
Handles all database operations for index compositions, performance,
and composition changes.

All SQL queries for index-related data are centralized here.
"""
from __future__ import annotations

from datetime import date
from typing import Sequence

from loguru import logger

from src.core.database import DatabaseManager, get_db_manager
from src.core.exceptions import DatabaseError
from src.models.domain import IndexConstituent, IndexPerformance, CompositionChange
from src.repositories.interfaces import IIndexRepository


class IndexRepository(IIndexRepository):
    """
    DuckDB implementation of index repository.

    Provides CRUD operations for index compositions, performance metrics,
    and composition changes. Uses parameterized queries for security.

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
    # Index Composition Operations
    # =========================================================================

    def save_composition(self, constituents: Sequence[IndexConstituent]) -> int:
        """Save index composition for a date using upsert."""
        if not constituents:
            return 0

        query = """
            INSERT INTO index_compositions (
                date, symbol, market_cap, market_cap_rank, weight,
                close_price, notional_value
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (date, symbol) DO UPDATE SET
                market_cap = EXCLUDED.market_cap,
                market_cap_rank = EXCLUDED.market_cap_rank,
                weight = EXCLUDED.weight,
                close_price = EXCLUDED.close_price,
                notional_value = EXCLUDED.notional_value
        """

        params = [
            (
                c.date, c.symbol, c.market_cap, c.market_cap_rank,
                c.weight, c.close_price, c.notional_value
            )
            for c in constituents
        ]

        try:
            self.db.execute_many(query, params)
            composition_date = constituents[0].date
            logger.info(f"Saved composition with {len(constituents)} constituents for {composition_date}")
            return len(constituents)
        except DatabaseError as e:
            logger.error(f"Failed to save composition: {e}")
            raise

    def get_composition(self, target_date: date) -> list[IndexConstituent]:
        """Get index composition for a specific date."""
        query = """
            SELECT ic.date, ic.symbol, ic.market_cap, ic.market_cap_rank,
                   ic.weight, ic.close_price, ic.notional_value,
                   sm.company_name
            FROM index_compositions ic
            LEFT JOIN stock_metadata sm ON ic.symbol = sm.symbol
            WHERE ic.date = ?
            ORDER BY ic.market_cap_rank
        """

        try:
            results = self.db.execute(query, (target_date,))
            return [
                IndexConstituent(
                    date=row[0],
                    symbol=row[1],
                    market_cap=row[2],
                    market_cap_rank=row[3],
                    weight=row[4],
                    close_price=row[5],
                    notional_value=row[6],
                    company_name=row[7]
                )
                for row in results
            ]
        except DatabaseError as e:
            logger.error(f"Failed to get composition for {target_date}: {e}")
            raise

    def get_compositions_range(
            self,
            start_date: date,
            end_date: date
    ) -> dict[date, list[IndexConstituent]]:
        """Get index compositions for a date range."""
        query = """
            SELECT ic.date, ic.symbol, ic.market_cap, ic.market_cap_rank,
                   ic.weight, ic.close_price, ic.notional_value,
                   sm.company_name
            FROM index_compositions ic
            LEFT JOIN stock_metadata sm ON ic.symbol = sm.symbol
            WHERE ic.date BETWEEN ? AND ?
            ORDER BY ic.date, ic.market_cap_rank
        """

        try:
            results = self.db.execute(query, (start_date, end_date))

            compositions: dict[date, list[IndexConstituent]] = {}
            for row in results:
                constituent = IndexConstituent(
                    date=row[0],
                    symbol=row[1],
                    market_cap=row[2],
                    market_cap_rank=row[3],
                    weight=row[4],
                    close_price=row[5],
                    notional_value=row[6],
                    company_name=row[7]
                )
                if constituent.date not in compositions:
                    compositions[constituent.date] = []
                compositions[constituent.date].append(constituent)

            return compositions
        except DatabaseError as e:
            logger.error(f"Failed to get compositions range: {e}")
            raise

    def delete_composition(self, target_date: date) -> int:
        """Delete index composition for a date."""
        query = "DELETE FROM index_compositions WHERE date = ?"

        try:
            # Get count before delete
            count_query = "SELECT COUNT(*) FROM index_compositions WHERE date = ?"
            count = self.db.execute(count_query, (target_date,))[0][0]

            self.db.execute(query, (target_date,))
            logger.info(f"Deleted {count} composition records for {target_date}")
            return count
        except DatabaseError as e:
            logger.error(f"Failed to delete composition for {target_date}: {e}")
            raise

    def composition_exists(self, target_date: date) -> bool:
        """Check if composition exists for a date."""
        query = "SELECT COUNT(*) FROM index_compositions WHERE date = ?"

        try:
            results = self.db.execute(query, (target_date,))
            return results[0][0] > 0
        except DatabaseError as e:
            logger.error(f"Failed to check composition existence: {e}")
            raise

    # =========================================================================
    # Index Performance Operations
    # =========================================================================

    def save_performance(self, performance: IndexPerformance) -> None:
        """Save index performance for a date using upsert."""
        query = """
            INSERT INTO index_performance (
                date, index_value, daily_return, cumulative_return,
                total_market_cap, num_constituents
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (date) DO UPDATE SET
                index_value = EXCLUDED.index_value,
                daily_return = EXCLUDED.daily_return,
                cumulative_return = EXCLUDED.cumulative_return,
                total_market_cap = EXCLUDED.total_market_cap,
                num_constituents = EXCLUDED.num_constituents
        """

        try:
            self.db.execute(query, (
                performance.date,
                performance.index_value,
                performance.daily_return,
                performance.cumulative_return,
                performance.total_market_cap,
                performance.num_constituents
            ))
            logger.debug(f"Saved performance for {performance.date}")
        except DatabaseError as e:
            logger.error(f"Failed to save performance: {e}")
            raise

    def save_performance_batch(
            self,
            performances: Sequence[IndexPerformance]
    ) -> int:
        """Save multiple index performance records."""
        if not performances:
            return 0

        query = """
            INSERT INTO index_performance (
                date, index_value, daily_return, cumulative_return,
                total_market_cap, num_constituents
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (date) DO UPDATE SET
                index_value = EXCLUDED.index_value,
                daily_return = EXCLUDED.daily_return,
                cumulative_return = EXCLUDED.cumulative_return,
                total_market_cap = EXCLUDED.total_market_cap,
                num_constituents = EXCLUDED.num_constituents
        """

        params = [
            (
                p.date, p.index_value, p.daily_return,
                p.cumulative_return, p.total_market_cap, p.num_constituents
            )
            for p in performances
        ]

        try:
            self.db.execute_many(query, params)
            logger.info(f"Saved {len(performances)} performance records")
            return len(performances)
        except DatabaseError as e:
            logger.error(f"Batch performance save failed: {e}")
            raise

    def get_performance(self, target_date: date) -> IndexPerformance | None:
        """Get index performance for a specific date."""
        query = """
            SELECT date, index_value, daily_return, cumulative_return,
                   total_market_cap, num_constituents
            FROM index_performance
            WHERE date = ?
        """

        try:
            results = self.db.execute(query, (target_date,))
            if not results:
                return None

            row = results[0]
            return IndexPerformance(
                date=row[0],
                index_value=row[1],
                daily_return=row[2],
                cumulative_return=row[3],
                total_market_cap=row[4],
                num_constituents=row[5]
            )
        except DatabaseError as e:
            logger.error(f"Failed to get performance for {target_date}: {e}")
            raise

    def get_performance_range(
            self,
            start_date: date,
            end_date: date
    ) -> list[IndexPerformance]:
        """Get index performance for a date range."""
        query = """
            SELECT date, index_value, daily_return, cumulative_return,
                   total_market_cap, num_constituents
            FROM index_performance
            WHERE date BETWEEN ? AND ?
            ORDER BY date
        """

        try:
            results = self.db.execute(query, (start_date, end_date))
            return [
                IndexPerformance(
                    date=row[0],
                    index_value=row[1],
                    daily_return=row[2],
                    cumulative_return=row[3],
                    total_market_cap=row[4],
                    num_constituents=row[5]
                )
                for row in results
            ]
        except DatabaseError as e:
            logger.error(f"Failed to get performance range: {e}")
            raise

    def delete_performance(self, target_date: date) -> bool:
        """Delete index performance for a date."""
        query = "DELETE FROM index_performance WHERE date = ?"

        try:
            # Check if exists
            exists = self.get_performance(target_date) is not None
            if exists:
                self.db.execute(query, (target_date,))
                logger.info(f"Deleted performance for {target_date}")
            return exists
        except DatabaseError as e:
            logger.error(f"Failed to delete performance: {e}")
            raise

    def get_latest_performance(self) -> IndexPerformance | None:
        """Get the most recent index performance."""
        query = """
            SELECT date, index_value, daily_return, cumulative_return,
                   total_market_cap, num_constituents
            FROM index_performance
            ORDER BY date DESC
            LIMIT 1
        """

        try:
            results = self.db.execute(query)
            if not results:
                return None

            row = results[0]
            return IndexPerformance(
                date=row[0],
                index_value=row[1],
                daily_return=row[2],
                cumulative_return=row[3],
                total_market_cap=row[4],
                num_constituents=row[5]
            )
        except DatabaseError as e:
            logger.error(f"Failed to get latest performance: {e}")
            raise

    # =========================================================================
    # Composition Changes Operations
    # =========================================================================

    def save_composition_changes(
            self,
            changes: Sequence[CompositionChange]
    ) -> int:
        """Save composition changes."""
        if not changes:
            return 0

        query = """
            INSERT INTO composition_changes (
                date, symbol, change_type, previous_rank, new_rank,
                market_cap
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (date, symbol, change_type) DO UPDATE SET
                previous_rank = EXCLUDED.previous_rank,
                new_rank = EXCLUDED.new_rank,
                market_cap = EXCLUDED.market_cap
        """

        params = [
            (
                c.date, c.symbol, c.change_type,
                c.previous_rank, c.new_rank, c.market_cap
            )
            for c in changes
        ]

        try:
            self.db.execute_many(query, params)
            logger.info(f"Saved {len(changes)} composition changes")
            return len(changes)
        except DatabaseError as e:
            logger.error(f"Failed to save composition changes: {e}")
            raise

    def get_composition_changes(
            self,
            target_date: date
    ) -> list[CompositionChange]:
        """Get composition changes for a specific date."""
        query = """
            SELECT cc.date, cc.symbol, cc.change_type, cc.previous_rank,
                   cc.new_rank, cc.market_cap, sm.company_name
            FROM composition_changes cc
            LEFT JOIN stock_metadata sm ON cc.symbol = sm.symbol
            WHERE cc.date = ?
            ORDER BY cc.change_type, cc.new_rank, cc.previous_rank
        """

        try:
            results = self.db.execute(query, (target_date,))
            return [
                CompositionChange(
                    date=row[0],
                    symbol=row[1],
                    change_type=row[2],
                    previous_rank=row[3],
                    new_rank=row[4],
                    market_cap=row[5],
                    company_name=row[6]
                )
                for row in results
            ]
        except DatabaseError as e:
            logger.error(f"Failed to get composition changes: {e}")
            raise

    def get_composition_changes_range(
            self,
            start_date: date,
            end_date: date
    ) -> list[CompositionChange]:
        """Get composition changes for a date range."""
        query = """
            SELECT cc.date, cc.symbol, cc.change_type, cc.previous_rank,
                   cc.new_rank, cc.market_cap, sm.company_name
            FROM composition_changes cc
            LEFT JOIN stock_metadata sm ON cc.symbol = sm.symbol
            WHERE cc.date BETWEEN ? AND ?
            ORDER BY cc.date, cc.change_type, cc.new_rank
        """

        try:
            results = self.db.execute(query, (start_date, end_date))
            return [
                CompositionChange(
                    date=row[0],
                    symbol=row[1],
                    change_type=row[2],
                    previous_rank=row[3],
                    new_rank=row[4],
                    market_cap=row[5],
                    company_name=row[6]
                )
                for row in results
            ]
        except DatabaseError as e:
            logger.error(f"Failed to get composition changes range: {e}")
            raise

    def delete_composition_changes(self, target_date: date) -> int:
        """Delete composition changes for a date."""
        query = "DELETE FROM composition_changes WHERE date = ?"

        try:
            # Get count before delete
            count_query = "SELECT COUNT(*) FROM composition_changes WHERE date = ?"
            count = self.db.execute(count_query, (target_date,))[0][0]

            self.db.execute(query, (target_date,))
            logger.info(f"Deleted {count} composition changes for {target_date}")
            return count
        except DatabaseError as e:
            logger.error(f"Failed to delete composition changes: {e}")
            raise

    # =========================================================================
    # Utility Methods
    # =========================================================================

    def get_index_date_range(self) -> tuple[date, date] | None:
        """Get the date range of index data."""
        query = """
            SELECT MIN(date), MAX(date)
            FROM index_performance
        """

        try:
            results = self.db.execute(query)
            if not results or results[0][0] is None:
                return None
            return (results[0][0], results[0][1])
        except DatabaseError as e:
            logger.error(f"Failed to get index date range: {e}")
            raise

    def get_trading_days(
            self,
            start_date: date,
            end_date: date
    ) -> list[date]:
        """Get all trading days with index data in range."""
        query = """
            SELECT DISTINCT date
            FROM index_performance
            WHERE date BETWEEN ? AND ?
            ORDER BY date
        """

        try:
            results = self.db.execute(query, (start_date, end_date))
            return [row[0] for row in results]
        except DatabaseError as e:
            logger.error(f"Failed to get trading days: {e}")
            raise

    def clear_index_data(
            self,
            start_date: date,
            end_date: date
    ) -> dict[str, int]:
        """Clear all index data for a date range."""
        tables = [
            ("index_compositions", "composition"),
            ("index_performance", "performance"),
            ("composition_changes", "changes")
        ]

        results = {}

        try:
            for table_name, key in tables:
                count_query = f"SELECT COUNT(*) FROM {table_name} WHERE date BETWEEN ? AND ?"
                count = self.db.execute(count_query, (start_date, end_date))[0][0]

                delete_query = f"DELETE FROM {table_name} WHERE date BETWEEN ? AND ?"
                self.db.execute(delete_query, (start_date, end_date))

                results[key] = count

            logger.info(f"Cleared index data from {start_date} to {end_date}: {results}")
            return results
        except DatabaseError as e:
            logger.error(f"Failed to clear index data: {e}")
            raise

    def get_days_with_composition_changes(
            self,
            start_date: date,
            end_date: date
    ) -> list[date]:
        """Get dates that have composition changes."""
        query = """
            SELECT DISTINCT date
            FROM composition_changes
            WHERE date BETWEEN ? AND ?
            ORDER BY date
        """

        try:
            results = self.db.execute(query, (start_date, end_date))
            return [row[0] for row in results]
        except DatabaseError as e:
            logger.error(f"Failed to get days with changes: {e}")
            raise

    def get_constituent_history(
            self,
            symbol: str,
            start_date: date,
            end_date: date
    ) -> list[IndexConstituent]:
        """Get history of a symbol's presence in the index."""
        query = """
            SELECT date, symbol, market_cap, market_cap_rank,
                   weight, close_price, notional_value
            FROM index_compositions
            WHERE symbol = ? AND date BETWEEN ? AND ?
            ORDER BY date
        """

        try:
            results = self.db.execute(query, (symbol.upper(), start_date, end_date))
            return [
                IndexConstituent(
                    date=row[0],
                    symbol=row[1],
                    market_cap=row[2],
                    market_cap_rank=row[3],
                    weight=row[4],
                    close_price=row[5],
                    notional_value=row[6]
                )
                for row in results
            ]
        except DatabaseError as e:
            logger.error(f"Failed to get constituent history: {e}")
            raise