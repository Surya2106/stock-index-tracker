"""
Data Ingestion Job

Standalone job for fetching and storing stock data.
This runs independently from the API service.

Usage:
    python -m scripts.run_ingestion [--days 30] [--provider yahoo]

    Or via Docker:
    docker-compose run --rm ingestion
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from typing import Literal

from loguru import logger

from config.settings import get_settings
from src.core.database import get_db_manager
from src.data_acquisition.base_provider import BaseDataProvider, StockDataResult
from src.data_acquisition.yahoo_provider import YahooFinanceProvider
from src.data_acquisition.polygon_provider import PolygonProvider
from src.models.domain import Stock, DailyStockData
from src.repositories.stock_repository import StockRepository


def create_data_provider(
        provider_name: Literal["yahoo", "polygon"] | None = None
) -> BaseDataProvider:
    """
    Factory function to create the appropriate data provider.

    Args:
        provider_name: Provider name. Uses settings if not provided.

    Returns:
        Configured data provider instance
    """
    settings = get_settings()
    provider = provider_name or settings.data_provider

    if provider == "polygon":
        if not settings.polygon_api_key:
            logger.warning("Polygon API key not set, falling back to Yahoo Finance")
            return YahooFinanceProvider()
        return PolygonProvider(api_key=settings.polygon_api_key)

    return YahooFinanceProvider()


class IngestionJob:
    """
    Data ingestion job that fetches stock data and stores it in the database.

    This job should be run as a standalone process, not via API.
    It handles:
    - Fetching stock universe
    - Downloading historical data
    - Storing metadata and daily data
    - Progress tracking and error handling

    Attributes:
        provider: Data provider instance
        repository: Stock repository instance
        settings: Application settings
    """

    def __init__(
            self,
            provider: BaseDataProvider | None = None,
            repository: StockRepository | None = None
    ):
        """
        Initialize the ingestion job.

        Args:
            provider: Optional data provider (uses factory if not provided)
            repository: Optional repository (uses default if not provided)
        """
        self.settings = get_settings()
        self.provider = provider or create_data_provider()
        self.repository = repository or StockRepository()

        # Statistics
        self.stats = {
            "symbols_processed": 0,
            "symbols_succeeded": 0,
            "symbols_failed": 0,
            "records_saved": 0,
            "errors": []
        }

    def run(
            self,
            days: int | None = None,
            start_date: date | None = None,
            end_date: date | None = None,
            symbols: list[str] | None = None
    ) -> dict:
        """
        Run the data ingestion job.

        Args:
            days: Number of trading days to fetch (default from settings)
            start_date: Optional specific start date
            end_date: Optional specific end date (default: today)
            symbols: Optional list of symbols (default: provider universe)

        Returns:
            Dictionary with job statistics
        """
        # Reset statistics
        self.stats = {
            "symbols_processed": 0,
            "symbols_succeeded": 0,
            "symbols_failed": 0,
            "records_saved": 0,
            "errors": []
        }

        # Determine date range
        if end_date is None:
            end_date = date.today()

        if start_date is None:
            days = days or self.settings.min_history_days
            # Add buffer days to account for weekends/holidays
            start_date = end_date - timedelta(days=int(days * 1.5))

        # Validate provider availability
        if not self.provider.is_available():
            error_msg = f"Data provider {self.provider.name} is not available"
            logger.error(error_msg)
            self.stats["errors"].append(error_msg)
            return self.stats

        # Get stock universe
        if symbols is None:
            symbols = self.provider.get_stock_universe()

        logger.info(f"Starting ingestion job")
        logger.info(f"Provider: {self.provider.name}")
        logger.info(f"Date range: {start_date} to {end_date}")
        logger.info(f"Symbols to process: {len(symbols)}")

        # Initialize database
        db_manager = get_db_manager()
        logger.info(f"Database: {db_manager.db_path}")

        # Process symbols
        total = len(symbols)

        for i, symbol in enumerate(symbols):
            current = i + 1
            self.stats["symbols_processed"] += 1

            # Progress logging
            if current % 10 == 0 or current == total:
                logger.info(f"Progress: {current}/{total} ({current / total * 100:.1f}%)")

            try:
                self._process_symbol(symbol, start_date, end_date)
                self.stats["symbols_succeeded"] += 1
            except Exception as e:
                self.stats["symbols_failed"] += 1
                error_msg = f"Failed to process {symbol}: {str(e)}"
                self.stats["errors"].append(error_msg)
                logger.warning(error_msg)

        # Log summary
        self._log_summary()

        return self.stats

    def _process_symbol(
            self,
            symbol: str,
            start_date: date,
            end_date: date
    ) -> None:
        """
        Process a single symbol: fetch data and store in database.

        Args:
            symbol: Stock ticker symbol
            start_date: Start date
            end_date: End date
        """
        logger.debug(f"Processing {symbol}")

        # Fetch data from provider
        result = self.provider.fetch_stock_data(symbol, start_date, end_date)

        if not result.success or not result.daily_data:
            if result.errors:
                raise Exception("; ".join(result.errors))
            raise Exception("No data returned")

        # Save stock metadata
        if result.stock:
            self.repository.save_stock_metadata(result.stock)

        # Save daily data in batches
        batch_size = 500
        daily_data = result.daily_data

        for i in range(0, len(daily_data), batch_size):
            batch = daily_data[i:i + batch_size]
            saved = self.repository.save_daily_data_batch(batch)
            self.stats["records_saved"] += saved

        logger.debug(f"Saved {len(daily_data)} records for {symbol}")

    def _log_summary(self) -> None:
        """Log job completion summary."""
        logger.info("=" * 50)
        logger.info("INGESTION JOB COMPLETE")
        logger.info("=" * 50)
        logger.info(f"Symbols processed: {self.stats['symbols_processed']}")
        logger.info(f"Symbols succeeded: {self.stats['symbols_succeeded']}")
        logger.info(f"Symbols failed: {self.stats['symbols_failed']}")
        logger.info(f"Records saved: {self.stats['records_saved']}")

        if self.stats["errors"]:
            logger.warning(f"Errors encountered: {len(self.stats['errors'])}")
            for error in self.stats["errors"][:10]:  # Show first 10 errors
                logger.warning(f"  - {error}")
            if len(self.stats["errors"]) > 10:
                logger.warning(f"  ... and {len(self.stats['errors']) - 10} more")

    def validate_data(self) -> dict:
        """
        Validate the ingested data.

        Returns:
            Dictionary with validation results
        """
        validation = {
            "is_valid": True,
            "total_symbols": 0,
            "total_records": 0,
            "date_range": None,
            "trading_days": 0,
            "issues": []
        }

        try:
            # Get all symbols
            symbols = self.repository.get_all_stock_symbols()
            validation["total_symbols"] = len(symbols)

            if len(symbols) == 0:
                validation["is_valid"] = False
                validation["issues"].append("No stock data in database")
                return validation

            # Get date range
            date_range = self.repository.get_date_range()
            if date_range:
                validation["date_range"] = {
                    "start": date_range[0].isoformat(),
                    "end": date_range[1].isoformat()
                }

                # Count trading days
                available_dates = self.repository.get_available_dates()
                validation["trading_days"] = len(available_dates)

                # Check minimum history
                if validation["trading_days"] < self.settings.min_history_days:
                    validation["is_valid"] = False
                    validation["issues"].append(
                        f"Insufficient history: {validation['trading_days']} days "
                        f"(minimum: {self.settings.min_history_days})"
                    )
            else:
                validation["is_valid"] = False
                validation["issues"].append("No date range found")

            # Check if we have enough stocks for index construction
            if validation["trading_days"] > 0:
                latest_date = date_range[1] if date_range else None
                if latest_date:
                    stock_count = self.repository.count_stocks_for_date(latest_date)
                    validation["stocks_on_latest_date"] = stock_count

                    if stock_count < self.settings.index_size:
                        validation["issues"].append(
                            f"Only {stock_count} stocks available on {latest_date} "
                            f"(need {self.settings.index_size} for index)"
                        )

            # Get total record count
            available_dates = self.repository.get_available_dates()
            for d in available_dates[-5:]:  # Sample last 5 days
                count = self.repository.count_stocks_for_date(d)
                validation["total_records"] += count

            logger.info(f"Validation complete: {'PASSED' if validation['is_valid'] else 'FAILED'}")

        except Exception as e:
            validation["is_valid"] = False
            validation["issues"].append(f"Validation error: {str(e)}")
            logger.error(f"Validation failed: {e}")

        return validation


def run_ingestion_cli():
    """
    Command-line entry point for the ingestion job.

    Parses arguments and runs the ingestion.
    """
    import argparse

    parser = argparse.ArgumentParser(
        description="Stock data ingestion job"
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="Number of trading days to fetch (default: from settings)"
    )
    parser.add_argument(
        "--provider",
        type=str,
        choices=["yahoo", "polygon"],
        default=None,
        help="Data provider to use (default: from settings)"
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Only validate existing data, don't fetch new data"
    )
    parser.add_argument(
        "--symbols",
        type=str,
        nargs="+",
        default=None,
        help="Specific symbols to fetch (default: full universe)"
    )

    args = parser.parse_args()

    # Configure logging
    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    logger.add(
        "logs/ingestion_{time:YYYY-MM-DD}.log",
        rotation="1 day",
        retention="7 days",
        level="DEBUG"
    )

    # Create provider
    provider = create_data_provider(args.provider) if args.provider else None

    # Create and run job
    job = IngestionJob(provider=provider)

    if args.validate_only:
        result = job.validate_data()
        if result["is_valid"]:
            logger.info("Data validation PASSED")
            sys.exit(0)
        else:
            logger.error("Data validation FAILED")
            for issue in result["issues"]:
                logger.error(f"  - {issue}")
            sys.exit(1)
    else:
        result = job.run(days=args.days, symbols=args.symbols)

        # Validate after ingestion
        validation = job.validate_data()

        if result["symbols_failed"] > 0 or not validation["is_valid"]:
            sys.exit(1)
        sys.exit(0)


if __name__ == "__main__":
    run_ingestion_cli()