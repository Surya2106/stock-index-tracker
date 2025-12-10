"""
Index Builder Service

Core service for constructing the equal-weighted stock index.

Equal-Weighted Index Principles:
--------------------------------
1. Each stock has the same notional weight (1/N where N = index size)
2. Daily rebalancing: weights are reset to equal at each day's close
3. Top N stocks selected by market cap each day
4. Index return = simple average of all constituent returns

Calculation Method:
------------------
1. For each trading day, select top 100 stocks by market cap
2. Assign equal weight = 1/100 = 0.01 (1%) to each stock
3. Calculate daily index return as average of constituent returns
4. Index Value(t) = Index Value(t-1) * (1 + Daily Return(t))
5. Starting index value = 100
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Sequence

from loguru import logger

from config.settings import get_settings
from src.core.cache import CacheManager, get_cache_manager
from src.core.exceptions import IndexBuildError, DataNotFoundError
from src.models.domain import (
    IndexConstituent,
    IndexPerformance,
    CompositionChange,
    IndexSnapshot,
    DailyStockData,
)
from src.models.schemas import BuildIndexResponse
from src.repositories.stock_repository import StockRepository
from src.repositories.index_repository import IndexRepository
from src.services.interfaces import IIndexBuilderService


class IndexBuilderService(IIndexBuilderService):
    """
    Service for building the equal-weighted stock index.

    This service implements the core index construction logic:
    - Selecting top N stocks by market cap
    - Assigning equal weights
    - Calculating returns
    - Detecting composition changes
    - Persisting results

    Attributes:
        stock_repo: Repository for stock data
        index_repo: Repository for index data
        cache: Cache manager for Redis
        settings: Application settings
    """

    # Starting index value
    BASE_INDEX_VALUE = 100.0

    def __init__(
            self,
            stock_repo: StockRepository | None = None,
            index_repo: IndexRepository | None = None,
            cache: CacheManager | None = None
    ):
        """
        Initialize the index builder service.

        Args:
            stock_repo: Stock repository instance
            index_repo: Index repository instance
            cache: Cache manager instance
        """
        self.stock_repo = stock_repo or StockRepository()
        self.index_repo = index_repo or IndexRepository()
        self.cache = cache or get_cache_manager()
        self.settings = get_settings()

    def build_index(
            self,
            start_date: date,
            end_date: date,
            index_size: int = 100
    ) -> BuildIndexResponse:
        """
        Build the equal-weighted index for a date range.

        This is the main entry point called by the API.
        """
        logger.info(f"Building index from {start_date} to {end_date} (size={index_size})")

        # Validate inputs
        self._validate_build_request(start_date, end_date, index_size)

        # Get available trading days
        available_dates = self.stock_repo.get_available_dates()
        trading_days = [d for d in available_dates if start_date <= d <= end_date]

        if not trading_days:
            raise DataNotFoundError(
                message=f"No trading data available between {start_date} and {end_date}",
                resource_type="trading_days"
            )

        trading_days.sort()
        logger.info(f"Found {len(trading_days)} trading days to process")

        # Clear existing index data for the date range
        self.index_repo.clear_index_data(start_date, end_date)

        # Build index day by day
        previous_snapshot: IndexSnapshot | None = None
        snapshots: list[IndexSnapshot] = []

        for i, trading_date in enumerate(trading_days):
            try:
                snapshot = self.build_index_for_date(
                    target_date=trading_date,
                    index_size=index_size,
                    previous_snapshot=previous_snapshot
                )
                snapshots.append(snapshot)
                previous_snapshot = snapshot

                # Progress logging
                if (i + 1) % 10 == 0:
                    logger.info(f"Processed {i + 1}/{len(trading_days)} days")

            except Exception as e:
                logger.warning(f"Failed to build index for {trading_date}: {e}")
                # Continue with next day rather than failing entirely
                continue

        if not snapshots:
            raise IndexBuildError(
                message="Failed to build index for any trading day",
                date=start_date.isoformat()
            )

        # Invalidate relevant cache entries
        self.cache.invalidate_index_cache()

        logger.info(f"Index build complete: {len(snapshots)} trading days processed")

        return BuildIndexResponse(
            success=True,
            start_date=trading_days[0],
            end_date=trading_days[-1],
            trading_days_processed=len(snapshots),
            message=f"Index built successfully for {len(snapshots)} trading days"
        )

    def build_index_for_date(
            self,
            target_date: date,
            index_size: int = 100,
            previous_snapshot: IndexSnapshot | None = None
    ) -> IndexSnapshot:
        """
        Build index for a single date.

        Steps:
        1. Get top N stocks by market cap
        2. Create constituents with equal weights
        3. Calculate daily return (if previous day exists)
        4. Detect composition changes
        5. Persist all data
        """
        logger.debug(f"Building index for {target_date}")

        # Step 1: Get top stocks by market cap
        top_stocks = self.stock_repo.get_top_stocks_by_market_cap(
            target_date=target_date,
            limit=index_size
        )

        if len(top_stocks) < index_size:
            logger.warning(
                f"Only {len(top_stocks)} stocks available on {target_date} "
                f"(requested {index_size})"
            )

        if not top_stocks:
            raise IndexBuildError(
                message=f"No stocks available for {target_date}",
                date=target_date.isoformat(),
                stocks_available=0
            )

        # Step 2: Create constituents with equal weights
        constituents = self._create_constituents(top_stocks, target_date)
        constituents = self.calculate_equal_weights(constituents)

        # Step 3: Calculate performance
        performance = self._calculate_performance(
            constituents=constituents,
            target_date=target_date,
            previous_snapshot=previous_snapshot
        )

        # Step 4: Detect composition changes
        changes: list[CompositionChange] = []
        if previous_snapshot:
            changes = self._detect_composition_changes(
                previous_snapshot=previous_snapshot,
                current_constituents=constituents,
                current_date=target_date
            )

        # Create snapshot
        snapshot = IndexSnapshot(
            date=target_date,
            constituents=constituents,
            performance=performance,
            changes=changes
        )

        # Step 5: Persist data
        self._persist_snapshot(snapshot)

        return snapshot

    def calculate_equal_weights(
            self,
            constituents: list[IndexConstituent]
    ) -> list[IndexConstituent]:
        """
        Assign equal weights to all constituents.

        Equal weight = 1 / number of constituents

        For 100 stocks: each stock gets 1% weight (0.01)
        """
        if not constituents:
            return constituents

        n = len(constituents)
        equal_weight = 1.0 / n

        for constituent in constituents:
            constituent.weight = equal_weight
            # Notional value represents the dollar amount allocated
            # Using a base index value of 100
            constituent.notional_value = self.BASE_INDEX_VALUE * equal_weight

        return constituents

    def _validate_build_request(
            self,
            start_date: date,
            end_date: date,
            index_size: int
    ) -> None:
        """Validate build request parameters."""
        today = date.today()

        if start_date > end_date:
            raise IndexBuildError(
                message="Start date must be before or equal to end date",
                details={"start_date": str(start_date), "end_date": str(end_date)}
            )

        if end_date > today:
            raise IndexBuildError(
                message="End date cannot be in the future",
                details={"end_date": str(end_date), "today": str(today)}
            )

        if index_size < 1 or index_size > 500:
            raise IndexBuildError(
                message="Index size must be between 1 and 500",
                details={"index_size": index_size}
            )

        # Check if we have data
        date_range = self.stock_repo.get_date_range()
        if not date_range:
            raise DataNotFoundError(
                message="No stock data available. Please run the ingestion job first.",
                resource_type="stock_data"
            )

        min_data_date, max_data_date = date_range
        if start_date < min_data_date:
            raise IndexBuildError(
                message=f"Start date {start_date} is before available data ({min_data_date})",
                date=str(start_date)
            )

    def _create_constituents(
            self,
            stocks: list[DailyStockData],
            target_date: date
    ) -> list[IndexConstituent]:
        """Create IndexConstituent objects from stock data."""
        # Get metadata for company names
        symbols = [s.symbol for s in stocks]
        metadata = self.stock_repo.get_stock_metadata_batch(symbols)

        constituents = []
        for rank, stock in enumerate(stocks, start=1):
            meta = metadata.get(stock.symbol)

            constituent = IndexConstituent(
                date=target_date,
                symbol=stock.symbol,
                market_cap=stock.market_cap,
                market_cap_rank=rank,
                weight=0.0,  # Will be set by calculate_equal_weights
                close_price=stock.close_price,
                company_name=meta.company_name if meta else None
            )
            constituents.append(constituent)

        return constituents

    def _calculate_performance(
            self,
            constituents: list[IndexConstituent],
            target_date: date,
            previous_snapshot: IndexSnapshot | None
    ) -> IndexPerformance:
        """
        Calculate index performance metrics.

        Equal-weighted index return calculation:
        - Get returns for each constituent from previous day
        - Daily index return = simple average of constituent returns
        - This assumes daily rebalancing to equal weights
        """
        total_market_cap = sum(c.market_cap for c in constituents)
        num_constituents = len(constituents)

        # First day - no previous data
        if previous_snapshot is None or not previous_snapshot.performance:
            return IndexPerformance(
                date=target_date,
                index_value=self.BASE_INDEX_VALUE,
                daily_return=0.0,
                cumulative_return=0.0,
                total_market_cap=total_market_cap,
                num_constituents=num_constituents
            )

        # Calculate daily return using equal-weighted average
        daily_return = self._calculate_daily_return(
            previous_snapshot=previous_snapshot,
            current_constituents=constituents
        )

        # Calculate new index value
        prev_index_value = previous_snapshot.performance.index_value
        index_value = prev_index_value * (1 + daily_return)

        # Calculate cumulative return from base
        cumulative_return = (index_value / self.BASE_INDEX_VALUE) - 1

        return IndexPerformance(
            date=target_date,
            index_value=index_value,
            daily_return=daily_return,
            cumulative_return=cumulative_return,
            total_market_cap=total_market_cap,
            num_constituents=num_constituents
        )

    def _calculate_daily_return(
            self,
            previous_snapshot: IndexSnapshot,
            current_constituents: list[IndexConstituent]
    ) -> float:
        """
        Calculate the equal-weighted daily return.

        For an equal-weighted index with daily rebalancing:
        Daily Return = (1/N) * Σ (Price_today / Price_yesterday - 1)

        where N is the number of constituents.

        Note: We use the PREVIOUS day's constituents for the calculation,
        as these are the stocks we were holding at end of previous day.
        """
        if not previous_snapshot.constituents:
            return 0.0

        # Create lookup for current prices
        current_prices = {c.symbol: c.close_price for c in current_constituents}

        # Calculate returns for each stock we held yesterday
        returns = []
        for prev_constituent in previous_snapshot.constituents:
            symbol = prev_constituent.symbol
            prev_price = prev_constituent.close_price

            # Get current price (stock might have exited the top 100)
            current_price = current_prices.get(symbol)

            if current_price is None:
                # Stock not in today's top 100 - need to look up its price
                stock_data = self.stock_repo.get_daily_data(
                    symbol=symbol,
                    target_date=current_constituents[0].date if current_constituents else None
                )
                if stock_data:
                    current_price = stock_data.close_price

            if current_price and prev_price and prev_price > 0:
                stock_return = (current_price / prev_price) - 1
                returns.append(stock_return)

        if not returns:
            return 0.0

        # Equal-weighted average return
        return sum(returns) / len(returns)

    def _detect_composition_changes(
            self,
            previous_snapshot: IndexSnapshot,
            current_constituents: list[IndexConstituent],
            current_date: date
    ) -> list[CompositionChange]:
        """
        Detect stocks that entered or exited the index.
        """
        previous_symbols = previous_snapshot.symbols
        current_symbols = {c.symbol for c in current_constituents}

        # Create lookup for ranks and market caps
        current_lookup = {c.symbol: c for c in current_constituents}
        previous_lookup = {c.symbol: c for c in previous_snapshot.constituents}

        changes = []

        # Stocks that entered (in current but not in previous)
        entered = current_symbols - previous_symbols
        for symbol in entered:
            constituent = current_lookup[symbol]
            changes.append(CompositionChange(
                date=current_date,
                symbol=symbol,
                change_type="ENTERED",
                previous_rank=None,
                new_rank=constituent.market_cap_rank,
                market_cap=constituent.market_cap,
                company_name=constituent.company_name
            ))

        # Stocks that exited (in previous but not in current)
        exited = previous_symbols - current_symbols
        for symbol in exited:
            constituent = previous_lookup[symbol]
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

    def _persist_snapshot(self, snapshot: IndexSnapshot) -> None:
        """Persist all snapshot data to database."""
        # Save composition
        if snapshot.constituents:
            self.index_repo.save_composition(snapshot.constituents)

        # Save performance
        if snapshot.performance:
            self.index_repo.save_performance(snapshot.performance)

        # Save composition changes
        if snapshot.changes:
            self.index_repo.save_composition_changes(snapshot.changes)

        logger.debug(f"Persisted snapshot for {snapshot.date}")