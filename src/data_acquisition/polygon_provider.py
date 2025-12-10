"""
Polygon.io Data Provider

Implementation of BaseDataProvider using Polygon.io API.
Requires an API key (free tier available at https://polygon.io/).

This is the recommended provider for production use due to its
reliability and official support.
"""
from __future__ import annotations

import time
from datetime import date, timedelta
from typing import Sequence

import requests
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import get_settings
from src.data_acquisition.base_provider import BaseDataProvider, StockDataResult
from src.models.domain import Stock, DailyStockData


class PolygonProvider(BaseDataProvider):
    """
    Polygon.io data provider.

    Fetches stock data from Polygon.io REST API.
    Requires API key (free tier: 5 calls/minute, paid: higher limits).

    Attributes:
        api_key: Polygon.io API key
        base_url: API base URL
        rate_limit_delay: Delay between API calls
    """

    BASE_URL = "https://api.polygon.io"

    # Common US large-cap stocks for the universe
    DEFAULT_UNIVERSE = [
        # Technology
        "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "NVDA", "META", "TSLA",
        "AVGO", "ORCL", "CSCO", "ADBE", "CRM", "ACN", "IBM", "INTC",
        "AMD", "QCOM", "TXN", "NOW", "INTU", "AMAT", "MU", "LRCX",
        "ADI", "KLAC", "SNPS", "CDNS", "MRVL", "FTNT", "PANW", "CRWD",

        # Financial Services
        "BRK.B", "JPM", "V", "MA", "BAC", "WFC", "GS", "MS", "SPGI",
        "BLK", "C", "AXP", "SCHW", "CB", "MMC", "PGR", "AON", "ICE",
        "CME", "MCO", "PNC", "USB", "TFC", "AIG", "MET", "PRU", "ALL",

        # Healthcare
        "UNH", "JNJ", "LLY", "PFE", "ABBV", "MRK", "TMO", "ABT", "DHR",
        "BMY", "AMGN", "MDT", "ISRG", "GILD", "CVS", "ELV", "CI", "SYK",
        "VRTX", "REGN", "ZTS", "BDX", "BSX", "HUM", "MCK", "HCA", "IDXX",

        # Consumer Discretionary
        "HD", "MCD", "NKE", "SBUX", "LOW", "TJX", "BKNG", "CMG", "ORLY",
        "AZO", "MAR", "HLT", "GM", "F", "ROST", "DHI", "LEN", "YUM",

        # Consumer Staples
        "PG", "KO", "PEP", "COST", "WMT", "PM", "MO", "MDLZ", "CL",
        "EL", "KMB", "GIS", "K", "HSY", "SYY", "KHC", "KR", "WBA",

        # Industrials
        "CAT", "DE", "UNP", "HON", "UPS", "BA", "RTX", "LMT", "GE",
        "MMM", "ETN", "ITW", "EMR", "PH", "ROK", "CMI", "PCAR", "FDX",
        "NSC", "CSX", "WM", "RSG", "GD", "NOC", "TDG",

        # Energy
        "XOM", "CVX", "COP", "SLB", "EOG", "MPC", "PSX", "VLO", "OXY",
        "PXD", "DVN", "HES", "HAL", "BKR", "FANG", "KMI", "WMB", "OKE",

        # Utilities
        "NEE", "DUK", "SO", "D", "AEP", "SRE", "EXC", "XEL", "PEG",
        "ED", "WEC", "ES", "AWK", "DTE", "PPL", "FE", "AEE", "CMS",

        # Real Estate
        "PLD", "AMT", "EQIX", "CCI", "PSA", "SPG", "O", "WELL", "DLR",
        "AVB", "EQR", "VTR", "ARE", "MAA", "UDR", "ESS", "PEAK", "HST",

        # Materials
        "LIN", "APD", "SHW", "ECL", "FCX", "NEM", "NUE", "DOW", "DD",
        "VMC", "MLM", "PPG", "ALB", "CTVA", "CF", "MOS", "IFF", "FMC",

        # Communication Services
        "DIS", "CMCSA", "NFLX", "T", "VZ", "TMUS", "CHTR", "EA", "TTWO",
        "OMC", "IPG", "LYV", "MTCH", "WBD", "PARA", "FOX", "FOXA", "NWS",
    ]

    def __init__(self, api_key: str | None = None, rate_limit_delay: float = 12.0):
        """
        Initialize Polygon provider.

        Args:
            api_key: Polygon.io API key. Uses settings if not provided.
            rate_limit_delay: Delay between API calls (free tier: 12s for 5/min)
        """
        super().__init__(name="Polygon.io", rate_limit_delay=rate_limit_delay)

        settings = get_settings()
        self.api_key = api_key or settings.polygon_api_key
        self._session = requests.Session()

        if self.api_key:
            self._session.params = {"apiKey": self.api_key}

    def get_stock_universe(self) -> list[str]:
        """Get the default stock universe."""
        return self.DEFAULT_UNIVERSE.copy()

    def is_available(self) -> bool:
        """Check if Polygon API is accessible with valid key."""
        if not self.api_key:
            logger.warning("Polygon API key not configured")
            return False

        try:
            response = self._session.get(
                f"{self.BASE_URL}/v3/reference/tickers",
                params={"limit": 1},
                timeout=10
            )
            return response.status_code == 200
        except Exception as e:
            logger.warning(f"Polygon availability check failed: {e}")
            return False

    def _make_request(self, endpoint: str, params: dict | None = None) -> dict | None:
        """
        Make an API request to Polygon.

        Args:
            endpoint: API endpoint path
            params: Optional query parameters

        Returns:
            JSON response or None on error
        """
        url = f"{self.BASE_URL}{endpoint}"

        try:
            response = self._session.get(url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.warning(f"Polygon API request failed: {e}")
            return None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=4, max=30)
    )
    def fetch_stock_data(
            self,
            symbol: str,
            start_date: date,
            end_date: date
    ) -> StockDataResult:
        """
        Fetch historical data for a single stock from Polygon.

        Args:
            symbol: Stock ticker symbol
            start_date: Start date
            end_date: End date

        Returns:
            StockDataResult with stock data
        """
        result = StockDataResult()

        if not self.api_key:
            result.add_error("Polygon API key not configured")
            return result

        try:
            # Fetch ticker details for metadata
            details = self._make_request(f"/v3/reference/tickers/{symbol}")

            if details and details.get("results"):
                info = details["results"]
                result.stock = Stock(
                    symbol=symbol,
                    company_name=info.get("name"),
                    sector=info.get("sic_description"),
                    industry=info.get("type"),
                    exchange=info.get("primary_exchange")
                )

            # Fetch aggregated bars (daily OHLCV)
            bars_data = self._make_request(
                f"/v2/aggs/ticker/{symbol}/range/1/day/{start_date}/{end_date}",
                params={"adjusted": "true", "sort": "asc", "limit": 5000}
            )

            if not bars_data or bars_data.get("resultsCount", 0) == 0:
                result.add_error(f"No price data returned for {symbol}")
                result.symbols_failed = 1
                return result

            # Fetch shares outstanding for market cap calculation
            shares_outstanding = self._get_shares_outstanding(symbol)

            # Process bars
            for bar in bars_data.get("results", []):
                # Convert timestamp to date
                timestamp_ms = bar.get("t", 0)
                trade_date = date.fromtimestamp(timestamp_ms / 1000)

                close_price = bar.get("c", 0)
                if close_price <= 0:
                    continue

                # Calculate market cap
                market_cap = None
                if shares_outstanding and shares_outstanding > 0:
                    market_cap = shares_outstanding * close_price

                if market_cap is None or market_cap <= 0:
                    # Try to get market cap from snapshot
                    market_cap = self._get_market_cap_snapshot(symbol)

                if market_cap is None or market_cap <= 0:
                    continue  # Skip records without valid market cap

                daily_data = DailyStockData(
                    symbol=symbol,
                    date=trade_date,
                    open_price=bar.get("o"),
                    high_price=bar.get("h"),
                    low_price=bar.get("l"),
                    close_price=close_price,
                    adjusted_close=close_price,  # Already adjusted
                    volume=bar.get("v"),
                    market_cap=market_cap,
                    shares_outstanding=shares_outstanding
                )
                result.daily_data.append(daily_data)

            if result.daily_data:
                result.symbols_fetched = 1
                logger.debug(f"Fetched {len(result.daily_data)} days for {symbol}")
            else:
                result.add_error(f"No valid data points for {symbol}")
                result.symbols_failed = 1

        except Exception as e:
            result.add_error(f"Error fetching {symbol}: {str(e)}")
            result.symbols_failed = 1
            logger.warning(f"Failed to fetch {symbol}: {e}")

        return result

    def _get_shares_outstanding(self, symbol: str) -> int | None:
        """Get shares outstanding from ticker details."""
        try:
            data = self._make_request(f"/v3/reference/tickers/{symbol}")
            if data and data.get("results"):
                return data["results"].get("share_class_shares_outstanding")
        except Exception:
            pass
        return None

    def _get_market_cap_snapshot(self, symbol: str) -> float | None:
        """Get market cap from ticker snapshot."""
        try:
            data = self._make_request(f"/v2/snapshot/locale/us/markets/stocks/tickers/{symbol}")
            if data and data.get("ticker"):
                return data["ticker"].get("market_cap")
        except Exception:
            pass
        return None

    def fetch_multiple_stocks(
            self,
            symbols: Sequence[str],
            start_date: date,
            end_date: date,
            progress_callback: callable | None = None
    ) -> StockDataResult:
        """
        Fetch historical data for multiple stocks.

        Note: Polygon free tier has strict rate limits (5 calls/min),
        so this will be slow for large symbol lists.

        Args:
            symbols: List of stock ticker symbols
            start_date: Start date
            end_date: End date
            progress_callback: Optional callback(current, total, symbol)

        Returns:
            Combined StockDataResult
        """
        result = StockDataResult()
        total = len(symbols)

        logger.info(f"Fetching data for {total} symbols from {start_date} to {end_date}")
        logger.info(f"Rate limit delay: {self.rate_limit_delay}s (may take a while)")

        for i, symbol in enumerate(symbols):
            current = i + 1

            if progress_callback:
                progress_callback(current, total, symbol)

            try:
                stock_result = self.fetch_stock_data(symbol, start_date, end_date)
                result.merge(stock_result)

                # Rate limiting - important for free tier!
                time.sleep(self.rate_limit_delay)

            except Exception as e:
                result.add_error(f"Failed to fetch {symbol}: {str(e)}")
                result.symbols_failed += 1
                logger.warning(f"Error fetching {symbol}: {e}")

        logger.info(
            f"Fetch complete: {result.symbols_fetched} successful, "
            f"{result.symbols_failed} failed"
        )

        return result

    def fetch_current_market_caps(
            self,
            symbols: Sequence[str]
    ) -> dict[str, float]:
        """
        Fetch current market capitalizations.

        Args:
            symbols: List of stock ticker symbols

        Returns:
            Dictionary mapping symbol to market cap
        """
        market_caps = {}

        for symbol in symbols:
            try:
                data = self._make_request(
                    f"/v2/snapshot/locale/us/markets/stocks/tickers/{symbol}"
                )

                if data and data.get("ticker"):
                    mc = data["ticker"].get("market_cap")
                    if mc:
                        market_caps[symbol] = mc

                time.sleep(self.rate_limit_delay)

            except Exception as e:
                logger.warning(f"Failed to get market cap for {symbol}: {e}")

        return market_caps

    def fetch_all_tickers(self, market: str = "stocks") -> list[dict]:
        """
        Fetch all available tickers from Polygon.

        Args:
            market: Market type (stocks, crypto, fx, etc.)

        Returns:
            List of ticker information dictionaries
        """
        tickers = []
        next_url = None

        while True:
            if next_url:
                response = self._session.get(next_url, timeout=30)
                data = response.json()
            else:
                data = self._make_request(
                    "/v3/reference/tickers",
                    params={
                        "market": market,
                        "active": "true",
                        "limit": 1000
                    }
                )

            if not data:
                break

            results = data.get("results", [])
            tickers.extend(results)

            next_url = data.get("next_url")
            if not next_url:
                break

            # Add API key to next_url
            if self.api_key and "apiKey" not in next_url:
                next_url += f"&apiKey={self.api_key}"

            time.sleep(self.rate_limit_delay)

        logger.info(f"Fetched {len(tickers)} tickers from Polygon")
        return tickers