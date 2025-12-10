"""
Index Retrieval Service

Service for retrieving index performance and composition data.
Implements caching strategy for efficient repeated queries.

Caching Strategy:
-----------------
- Performance data: Cached by date range
- Composition data: Cached by single date
- Cache TTL: 1 hour (configurable)
- Cache invalidation: On index rebuild
"""
from __future__ import annotations

from datetime import date

from loguru import logger

from config.settings import get_settings
from src.core.cache import CacheManager, get_cache_manager
from src.core.exceptions import DataNotFoundError
from src.models.domain import IndexConstituent, IndexPerformance
from src.models.schemas import (
    IndexPerformanceResponse,
    IndexPerformanceItem,
    IndexCompositionResponse,
    IndexCompositionItem,
)
from src.repositories.stock_repository import StockRepository
from src.repositories.index_repository import IndexRepository
from src.services.interfaces import IIndexRetrievalService


class IndexRetrievalService(IIndexRetrievalService):
    """
    Service for retrieving index data with caching.

    Provides read-only access to index performance and composition,
    with Redis caching for improved performance.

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
        Initialize the retrieval service.

        Args:
            stock_repo: Stock repository instance
            index_repo: Index repository instance
            cache: Cache manager instance
        """
        self.stock_repo = stock_repo or StockRepository()
        self.index_repo = index_repo or IndexRepository()
        self.cache = cache or get_cache_manager()
        self.settings = get_settings()

    def get_performance(
            self,
            start_date: date,
            end_date: date
    ) -> IndexPerformanceResponse:
        """
        Get index performance for a date range.

        Checks cache first, falls back to database.
        Results include daily returns and cumulative returns.
        """
        logger.debug(f"Getting performance for {start_date} to {end_date}")

        # Try cache first
        cache_key = CacheManager.performance_key(
            start_date.isoformat(),
            end_date.isoformat()
        )
        cached_data = self.cache.get(cache_key)

        if cached_data:
            logger.debug("Performance data retrieved from cache")
            return IndexPerformanceResponse(**cached_data)

        # Fetch from database
        performances = self.index_repo.get_performance_range(start_date, end_date)

        if not performances:
            raise DataNotFoundError(
                message=f"No index data found for {start_date} to {end_date}. "
                        "Please build the index first using POST /build-index",
                resource_type="index_performance"
            )

        # Convert to response format
        performance_items = [
            IndexPerformanceItem(
                date=p.date,
                index_value=round(p.index_value, 4),
                daily_return=round(p.daily_return, 6) if p.daily_return else None,
                cumulative_return=round(p.cumulative_return, 6) if p.cumulative_return else None
            )
            for p in performances
        ]

        # Calculate total return for the period
        total_return = None
        if len(performances) >= 2:
            first_value = performances[0].index_value
            last_value = performances[-1].index_value
            if first_value > 0:
                total_return = (last_value / first_value) - 1

        response = IndexPerformanceResponse(
            start_date=start_date,
            end_date=end_date,
            total_return=round(total_return, 6) if total_return else None,
            trading_days=len(performances),
            performance=performance_items
        )

        # Cache the response
        self.cache.set(cache_key, response.model_dump(mode="json"))

        return response

    def get_composition(
            self,
            target_date: date
    ) -> IndexCompositionResponse:
        """
        Get index composition for a specific date.

        Returns the constituent list with market caps and weights.
        Results are cached for repeated queries.
        """
        logger.debug(f"Getting composition for {target_date}")

        # Try cache first
        cache_key = CacheManager.composition_key(target_date.isoformat())
        cached_data = self.cache.get(cache_key)

        if cached_data:
            logger.debug("Composition data retrieved from cache")
            return IndexCompositionResponse(**cached_data)

        # Fetch from database
        constituents = self.index_repo.get_composition(target_date)

        if not constituents:
            # Check if we have any index data at all
            date_range = self.index_repo.get_index_date_range()

            if date_range:
                min_date, max_date = date_range
                raise DataNotFoundError(
                    message=f"No composition data for {target_date}. "
                            f"Index data available from {min_date} to {max_date}",
                    resource_type="index_composition",
                    resource_id=target_date.isoformat()
                )
            else:
                raise DataNotFoundError(
                    message="No index data found. Please build the index first "
                            "using POST /build-index",
                    resource_type="index_composition"
                )

        # Calculate total market cap
        total_market_cap = sum(c.market_cap for c in constituents)

        # Convert to response format
        composition_items = [
            IndexCompositionItem(
                rank=c.market_cap_rank,
                symbol=c.symbol,
                company_name=c.company_name,
                market_cap=c.market_cap,
                weight=round(c.weight, 6),
                close_price=round(c.close_price, 2)
            )
            for c in constituents
        ]

        response = IndexCompositionResponse(
            date=target_date,
            total_market_cap=total_market_cap,
            num_constituents=len(constituents),
            constituents=composition_items
        )

        # Cache the response
        self.cache.set(cache_key, response.model_dump(mode="json"))

        return response

    def get_available_date_range(self) -> tuple[date, date] | None:
        """
        Get the date range for which index data is available.

        Returns:
            Tuple of (min_date, max_date) or None if no data
        """
        return self.index_repo.get_index_date_range()

    def get_performance_summary(
            self,
            start_date: date,
            end_date: date
    ) -> dict:
        """
        Get a summary of performance metrics for the period.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Dictionary with summary statistics
        """
        performances = self.index_repo.get_performance_range(start_date, end_date)

        if not performances:
            return {
                "trading_days": 0,
                "data_available": False
            }

        # Extract daily returns
        daily_returns = [
            p.daily_return for p in performances
            if p.daily_return is not None
        ]

        if not daily_returns:
            return {
                "trading_days": len(performances),
                "data_available": True,
                "returns_available": False
            }

        # Calculate statistics
        import statistics

        total_return = (performances[-1].index_value / performances[0].index_value) - 1
        avg_daily_return = statistics.mean(daily_returns)

        # Standard deviation
        std_dev = statistics.stdev(daily_returns) if len(daily_returns) > 1 else 0

        # Best and worst days
        best_day = max(daily_returns)
        worst_day = min(daily_returns)

        # Positive/negative days
        positive_days = sum(1 for r in daily_returns if r > 0)
        negative_days = sum(1 for r in daily_returns if r < 0)

        return {
            "trading_days": len(performances),
            "data_available": True,
            "returns_available": True,
            "total_return": round(total_return, 6),
            "average_daily_return": round(avg_daily_return, 6),
            "daily_volatility": round(std_dev, 6),
            "annualized_volatility": round(std_dev * (252 ** 0.5), 6),
            "best_day": round(best_day, 6),
            "worst_day": round(worst_day, 6),
            "positive_days": positive_days,
            "negative_days": negative_days,
            "win_rate": round(positive_days / len(daily_returns), 4) if daily_returns else 0,
            "start_index_value": round(performances[0].index_value, 4),
            "end_index_value": round(performances[-1].index_value, 4)
        }

    def get_constituent_details(
            self,
            symbol: str,
            start_date: date,
            end_date: date
    ) -> dict:
        """
        Get details about a specific constituent over time.

        Args:
            symbol: Stock symbol
            start_date: Start date
            end_date: End date

        Returns:
            Dictionary with constituent details
        """
        history = self.index_repo.get_constituent_history(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date
        )

        if not history:
            return {
                "symbol": symbol,
                "found": False,
                "message": f"{symbol} was not in the index during this period"
            }

        # Get stock metadata
        metadata = self.stock_repo.get_stock_metadata(symbol)

        # Calculate statistics
        ranks = [h.market_cap_rank for h in history]
        market_caps = [h.market_cap for h in history]

        return {
            "symbol": symbol,
            "found": True,
            "company_name": metadata.company_name if metadata else None,
            "sector": metadata.sector if metadata else None,
            "days_in_index": len(history),
            "first_appearance": history[0].date.isoformat(),
            "last_appearance": history[-1].date.isoformat(),
            "average_rank": round(sum(ranks) / len(ranks), 1),
            "best_rank": min(ranks),
            "worst_rank": max(ranks),
            "average_market_cap": round(sum(market_caps) / len(market_caps), 0),
            "history": [
                {
                    "date": h.date.isoformat(),
                    "rank": h.market_cap_rank,
                    "market_cap": h.market_cap,
                    "close_price": h.close_price
                }
                for h in history
            ]
        }