"""
Composition Service

Service for tracking and analyzing index composition changes.

Composition Changes:
-------------------
- ENTERED: Stock joined the top 100 by market cap
- EXITED: Stock fell out of the top 100 by market cap

Changes occur when a stock's market cap ranking crosses the
index threshold (e.g., moving from rank 101 to 99 or vice versa).
"""
from __future__ import annotations

from datetime import date
from collections import defaultdict

from loguru import logger

from config.settings import get_settings
from src.core.cache import CacheManager, get_cache_manager
from src.core.exceptions import DataNotFoundError
from src.models.domain import CompositionChange
from src.models.schemas import (
    CompositionChangesResponse,
    CompositionChangeItem,
)
from src.repositories.stock_repository import StockRepository
from src.repositories.index_repository import IndexRepository
from src.services.interfaces import ICompositionService


class CompositionService(ICompositionService):
    """
    Service for tracking and analyzing composition changes.

    Provides detailed information about when and why stocks
    entered or exited the index.

    Attributes:
        stock_repo: Repository for stock data
        index_repo: Repository for index data
        cache: Cache manager for Redis
        settings: Application settings
    """

    def __init__(
            self,
            stock_repo: StockRepository | None = None,
            index_repo: IndexRepository | None = None,
            cache: CacheManager | None = None
    ):
        """
        Initialize the composition service.

        Args:
            stock_repo: Stock repository instance
            index_repo: Index repository instance
            cache: Cache manager instance
        """
        self.stock_repo = stock_repo or StockRepository()
        self.index_repo = index_repo or IndexRepository()
        self.cache = cache or get_cache_manager()
        self.settings = get_settings()

    def get_composition_changes(
            self,
            start_date: date,
            end_date: date
    ) -> CompositionChangesResponse:
        """
        Get all composition changes for a date range.

        Returns a list of all stocks that entered or exited the index,
        grouped by date with details about the change.
        """
        logger.debug(f"Getting composition changes for {start_date} to {end_date}")

        # Try cache first
        cache_key = CacheManager.changes_key(
            start_date.isoformat(),
            end_date.isoformat()
        )
        cached_data = self.cache.get(cache_key)

        if cached_data:
            logger.debug("Composition changes retrieved from cache")
            return CompositionChangesResponse(**cached_data)

        # Fetch from database
        changes = self.index_repo.get_composition_changes_range(start_date, end_date)

        # Get days with changes for counting
        days_with_changes = self.index_repo.get_days_with_composition_changes(
            start_date, end_date
        )

        # Convert to response format
        change_items = [
            CompositionChangeItem(
                date=c.date,
                symbol=c.symbol,
                company_name=c.company_name,
                change_type=c.change_type,
                previous_rank=c.previous_rank,
                new_rank=c.new_rank,
                market_cap=c.market_cap
            )
            for c in changes
        ]

        response = CompositionChangesResponse(
            start_date=start_date,
            end_date=end_date,
            total_changes=len(changes),
            days_with_changes=len(days_with_changes),
            changes=change_items
        )

        # Cache the response
        self.cache.set(cache_key, response.model_dump(mode="json"))

        return response

    def detect_changes(
            self,
            previous_date: date,
            current_date: date
    ) -> list[CompositionChange]:
        """
        Detect composition changes between two consecutive trading days.

        Args:
            previous_date: Previous trading day
            current_date: Current trading day

        Returns:
            List of CompositionChange events
        """
        # Get compositions for both dates
        prev_composition = self.index_repo.get_composition(previous_date)
        curr_composition = self.index_repo.get_composition(current_date)

        if not prev_composition or not curr_composition:
            return []

        # Create symbol sets
        prev_symbols = {c.symbol for c in prev_composition}
        curr_symbols = {c.symbol for c in curr_composition}

        # Create lookups
        prev_lookup = {c.symbol: c for c in prev_composition}
        curr_lookup = {c.symbol: c for c in curr_composition}

        changes = []

        # Stocks that entered
        for symbol in curr_symbols - prev_symbols:
            constituent = curr_lookup[symbol]
            changes.append(CompositionChange(
                date=current_date,
                symbol=symbol,
                change_type="ENTERED",
                previous_rank=None,
                new_rank=constituent.market_cap_rank,
                market_cap=constituent.market_cap,
                company_name=constituent.company_name
            ))

        # Stocks that exited
        for symbol in prev_symbols - curr_symbols:
            constituent = prev_lookup[symbol]
            changes.append(CompositionChange(
                date=current_date,
                symbol=symbol,
                change_type="EXITED",
                previous_rank=constituent.market_cap_rank,
                new_rank=None,
                market_cap=constituent.market_cap,
                company_name=constituent.company_name
            ))

        return changes

    def get_turnover_statistics(
            self,
            start_date: date,
            end_date: date
    ) -> dict:
        """
        Calculate turnover statistics for the period.

        Turnover measures how frequently the index composition changes.
        High turnover = more trading required to track the index.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Dictionary with turnover metrics
        """
        changes = self.index_repo.get_composition_changes_range(start_date, end_date)
        trading_days = self.index_repo.get_trading_days(start_date, end_date)

        if not trading_days:
            return {
                "trading_days": 0,
                "data_available": False
            }

        # Count entries and exits
        entries = [c for c in changes if c.change_type == "ENTERED"]
        exits = [c for c in changes if c.change_type == "EXITED"]

        # Group changes by date
        changes_by_date = defaultdict(list)
        for c in changes:
            changes_by_date[c.date].append(c)

        # Calculate metrics
        num_trading_days = len(trading_days)
        days_with_changes = len(changes_by_date)

        # One-way turnover: number of changes / (2 * index size * trading days)
        # We divide by 2 because each rebalance has both entry and exit
        index_size = self.settings.index_size
        one_way_turnover = len(changes) / (2 * index_size * num_trading_days) if num_trading_days > 0 else 0

        # Annualized turnover (assuming 252 trading days)
        annualized_turnover = one_way_turnover * 252

        # Get most frequently traded stocks
        entry_counts = defaultdict(int)
        exit_counts = defaultdict(int)

        for c in changes:
            if c.change_type == "ENTERED":
                entry_counts[c.symbol] += 1
            else:
                exit_counts[c.symbol] += 1

        # Find stocks with multiple entries/exits (frequent traders)
        frequent_traders = set()
        for symbol in entry_counts:
            if entry_counts[symbol] > 1:
                frequent_traders.add(symbol)
        for symbol in exit_counts:
            if exit_counts[symbol] > 1:
                frequent_traders.add(symbol)

        return {
            "trading_days": num_trading_days,
            "data_available": True,
            "total_changes": len(changes),
            "total_entries": len(entries),
            "total_exits": len(exits),
            "days_with_changes": days_with_changes,
            "days_without_changes": num_trading_days - days_with_changes,
            "change_frequency": round(days_with_changes / num_trading_days, 4) if num_trading_days > 0 else 0,
            "avg_changes_per_day": round(len(changes) / num_trading_days, 2) if num_trading_days > 0 else 0,
            "one_way_turnover": round(one_way_turnover, 6),
            "annualized_turnover": round(annualized_turnover, 4),
            "frequent_traders": list(frequent_traders),
            "frequent_traders_count": len(frequent_traders)
        }

    def get_changes_summary_by_date(
            self,
            start_date: date,
            end_date: date
    ) -> list[dict]:
        """
        Get a summary of changes grouped by date.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            List of dictionaries with daily change summaries
        """
        changes = self.index_repo.get_composition_changes_range(start_date, end_date)

        # Group by date
        changes_by_date = defaultdict(lambda: {"entries": [], "exits": []})

        for c in changes:
            if c.change_type == "ENTERED":
                changes_by_date[c.date]["entries"].append({
                    "symbol": c.symbol,
                    "company_name": c.company_name,
                    "new_rank": c.new_rank,
                    "market_cap": c.market_cap
                })
            else:
                changes_by_date[c.date]["exits"].append({
                    "symbol": c.symbol,
                    "company_name": c.company_name,
                    "previous_rank": c.previous_rank,
                    "market_cap": c.market_cap
                })

        # Convert to list sorted by date
        result = []
        for change_date in sorted(changes_by_date.keys()):
            data = changes_by_date[change_date]
            result.append({
                "date": change_date.isoformat(),
                "num_entries": len(data["entries"]),
                "num_exits": len(data["exits"]),
                "entries": data["entries"],
                "exits": data["exits"]
            })

        return result

    def get_stock_change_history(
            self,
            symbol: str,
            start_date: date,
            end_date: date
    ) -> dict:
        """
        Get the change history for a specific stock.

        Args:
            symbol: Stock symbol
            start_date: Start date
            end_date: End date

        Returns:
            Dictionary with stock's change history
        """
        all_changes = self.index_repo.get_composition_changes_range(start_date, end_date)

        # Filter for this symbol
        stock_changes = [c for c in all_changes if c.symbol == symbol.upper()]

        if not stock_changes:
            return {
                "symbol": symbol.upper(),
                "found": False,
                "message": f"No changes found for {symbol} in this period"
            }

        # Get stock metadata
        metadata = self.stock_repo.get_stock_metadata(symbol)

        return {
            "symbol": symbol.upper(),
            "found": True,
            "company_name": metadata.company_name if metadata else None,
            "total_changes": len(stock_changes),
            "entries": sum(1 for c in stock_changes if c.change_type == "ENTERED"),
            "exits": sum(1 for c in stock_changes if c.change_type == "EXITED"),
            "changes": [
                {
                    "date": c.date.isoformat(),
                    "change_type": c.change_type,
                    "previous_rank": c.previous_rank,
                    "new_rank": c.new_rank,
                    "market_cap": c.market_cap
                }
                for c in stock_changes
            ]
        }

    def get_stable_constituents(
            self,
            start_date: date,
            end_date: date
    ) -> list[dict]:
        """
        Get stocks that remained in the index throughout the period.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            List of stable constituents with their statistics
        """
        # Get all compositions in range
        compositions = self.index_repo.get_compositions_range(start_date, end_date)

        if not compositions:
            return []

        # Find stocks present on every trading day
        all_dates = sorted(compositions.keys())

        if not all_dates:
            return []

        # Start with first day's constituents
        stable_symbols = {c.symbol for c in compositions[all_dates[0]]}

        # Intersect with each subsequent day
        for d in all_dates[1:]:
            day_symbols = {c.symbol for c in compositions[d]}
            stable_symbols &= day_symbols

        if not stable_symbols:
            return []

        # Get details for stable constituents
        results = []

        for symbol in sorted(stable_symbols):
            # Get all appearances
            appearances = []
            for d in all_dates:
                for c in compositions[d]:
                    if c.symbol == symbol:
                        appearances.append(c)
                        break

            if appearances:
                ranks = [a.market_cap_rank for a in appearances]
                metadata = self.stock_repo.get_stock_metadata(symbol)

                results.append({
                    "symbol": symbol,
                    "company_name": metadata.company_name if metadata else None,
                    "days_in_index": len(appearances),
                    "average_rank": round(sum(ranks) / len(ranks), 1),
                    "best_rank": min(ranks),
                    "worst_rank": max(ranks),
                    "rank_volatility": round(max(ranks) - min(ranks), 0)
                })

        # Sort by average rank
        results.sort(key=lambda x: x["average_rank"])

        return results