"""
Data Acquisition Module

Handles fetching stock data from external providers and ingestion into database.

Components:
- BaseDataProvider: Abstract base class for data providers
- YahooFinanceProvider: Yahoo Finance implementation (free, no API key)
- PolygonProvider: Polygon.io implementation (requires API key)
- IngestionJob: Standalone job for data ingestion

Data Source Evaluation:
-----------------------
Yahoo Finance (yfinance):
    Pros:
        - Free, no API key required
        - Good historical data coverage
        - Includes market cap data directly
        - Easy-to-use Python library
    Cons:
        - Unofficial API (may break without notice)
        - Rate limiting can be aggressive
        - Data quality can vary
        - No official support

Polygon.io:
    Pros:
        - Official API with excellent documentation
        - High data quality and reliability
        - Good rate limits on paid tiers
        - Real-time data available
        - Official support
    Cons:
        - Free tier has limitations (5 API calls/min)
        - Market cap requires calculation (shares * price)
        - Requires API key management
        - Historical data limited on free tier

Recommendation:
    - Development/Testing: Use Yahoo Finance (free, easy setup)
    - Production: Use Polygon.io (more reliable, better support)
"""

from src.data_acquisition.base_provider import BaseDataProvider, StockDataResult
from src.data_acquisition.yahoo_provider import YahooFinanceProvider
from src.data_acquisition.polygon_provider import PolygonProvider
from src.data_acquisition.ingestion_job import IngestionJob, create_data_provider

__all__ = [
    "BaseDataProvider",
    "StockDataResult",
    "YahooFinanceProvider",
    "PolygonProvider",
    "IngestionJob",
    "create_data_provider",
]