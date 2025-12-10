"""
Yahoo Finance Data Provider

Implementation of BaseDataProvider using yfinance library.
This is the recommended provider for development and testing
as it requires no API key.

Note: Yahoo Finance is an unofficial API and may break without notice.
For production use, consider Polygon.io or another official API.
"""
from __future__ import annotations

import time
from datetime import date, timedelta
from typing import Sequence

import yfinance as yf
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from src.data_acquisition.base_provider import BaseDataProvider, StockDataResult
from src.models.domain import Stock, DailyStockData


class YahooFinanceProvider(BaseDataProvider):
    """
    Yahoo Finance data provider using yfinance library.

    Fetches stock data including prices and market capitalization
    from Yahoo Finance. Free to use, no API key required.

    Attributes:
        name: Provider name
        rate_limit_delay: Delay between API calls
    """

    # Major US stock symbols for the universe
    # Combines S&P 500-like large caps with other major stocks
    DEFAULT_UNIVERSE = [
        # Technology
        "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "NVDA", "META", "TSLA",
        "AVGO", "ORCL", "CSCO", "ADBE", "CRM", "ACN", "IBM", "INTC",
        "AMD", "QCOM", "TXN", "NOW", "INTU", "AMAT", "MU", "LRCX",
        "ADI", "KLAC", "SNPS", "CDNS", "MRVL", "FTNT", "PANW", "CRWD",

        # Financial Services
        "BRK-B", "JPM", "V", "MA", "BAC", "WFC", "GS", "MS", "SPGI",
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

    def __init__(self, rate_limit_delay: float = 0.2):
        """
        Initialize Yahoo Finance provider.

        Args:
            rate_limit_delay: Delay between API calls in seconds
        """
        super().__init__(name="Yahoo Finance", rate_limit_delay=rate_limit_delay)
        self._session = None

    def get_stock_universe(self) -> list[str]:
        """Get the default stock universe."""
        return self.DEFAULT_UNIVERSE.copy()

    def is_available(self) -> bool:
        """Check if Yahoo Finance is accessible."""
        try:
            # Try to fetch a simple quote
            ticker = yf.Ticker("AAPL")
            info = ticker.fast_info
            return info is not None
        except Exception as e:
            logger.warning(f"Yahoo Finance availability check failed: {e}")
            return False

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def fetch_stock_data(
            self,
            symbol: str,
            start_date: date,
            end_date: date
    ) -> StockDataResult:
        """
        Fetch historical data for a single stock from Yahoo Finance.

        Args:
            symbol: Stock ticker symbol
            start_date: Start date for historical data
            end_date: End date for historical data

        Returns:
            StockDataResult with stock metadata and daily data
        """
        result = StockDataResult()

        try:
            ticker = yf.Ticker(symbol)

            # Fetch historical price data
            # Add one day to end_date because yfinance end is exclusive
            hist = ticker.history(
                start=start_date.isoformat(),
                end=(end_date + timedelta(days=1)).isoformat(),
                auto_adjust=False
            )

            if hist.empty:
                result.add_error(f"No data returned for {symbol}")
                result.symbols_failed = 1
                return result

            # Get stock info for metadata and market cap
            try:
                info = ticker.info
                fast_info = ticker.fast_info
            except Exception:
                info = {}
                fast_info = None

            # Extract metadata
            result.stock = Stock(
                symbol=symbol,
                company_name=info.get("longName") or info.get("shortName"),
                sector=info.get("sector"),
                industry=info.get("industry"),
                exchange=info.get("exchange")
            )

            # Get market cap and shares outstanding
            market_cap = None
            shares_outstanding = None

            if fast_info:
                try:
                    market_cap = fast_info.market_cap
                    shares_outstanding = fast_info.shares
                except Exception:
                    pass

            if market_cap is None:
                market_cap = info.get("marketCap")
            if shares_outstanding is None:
                shares_outstanding = info.get("sharesOutstanding")

            # Process historical data
            for idx, row in hist.iterrows():
                trade_date = idx.date() if hasattr(idx, 'date') else idx

                # Calculate market cap for this date if we have shares outstanding
                daily_market_cap = market_cap
                if shares_outstanding and row.get("Close"):
                    daily_market_cap = shares_outstanding * row["Close"]

                if daily_market_cap is None or daily_market_cap <= 0:
                    # Skip records without valid market cap
                    continue

                daily_data = DailyStockData(
                    symbol=symbol,
                    date=trade_date,
                    open_price=row.get("Open"),
                    high_price=row.get("High"),
                    low_price=row.get("Low"),
                    close_price=row["Close"],
                    adjusted_close=row.get("Adj Close"),
                    volume=int(row.get("Volume", 0)) if row.get("Volume") else None,
                    market_cap=daily_market_cap,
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

    def fetch_multiple_stocks(
            self,
            symbols: Sequence[str],
            start_date: date,
            end_date: date,
            progress_callback: callable | None = None
    ) -> StockDataResult:
        """
        Fetch historical data for multiple stocks.

        Uses batch downloading where possible for efficiency.

        Args:
            symbols: List of stock ticker symbols
            start_date: Start date
            end_date: End date
            progress_callback: Optional callback(current, total, symbol)

        Returns:
            Combined StockDataResult for all symbols
        """
        result = StockDataResult()
        total = len(symbols)

        logger.info(f"Fetching data for {total} symbols from {start_date} to {end_date}")

        # Process in batches to handle rate limiting
        batch_size = 50

        for i in range(0, total, batch_size):
            batch = symbols[i:i + batch_size]

            for j, symbol in enumerate(batch):
                current = i + j + 1

                if progress_callback:
                    progress_callback(current, total, symbol)

                try:
                    stock_result = self.fetch_stock_data(symbol, start_date, end_date)
                    result.merge(stock_result)

                    # Rate limiting
                    time.sleep(self.rate_limit_delay)

                except Exception as e:
                    result.add_error(f"Failed to fetch {symbol}: {str(e)}")
                    result.symbols_failed += 1
                    logger.warning(f"Error fetching {symbol}: {e}")

            # Longer pause between batches
            if i + batch_size < total:
                time.sleep(1.0)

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
        Fetch current market capitalizations for symbols.

        Args:
            symbols: List of stock ticker symbols

        Returns:
            Dictionary mapping symbol to market cap
        """
        market_caps = {}

        for symbol in symbols:
            try:
                ticker = yf.Ticker(symbol)
                fast_info = ticker.fast_info

                if fast_info and fast_info.market_cap:
                    market_caps[symbol] = fast_info.market_cap
                else:
                    info = ticker.info
                    if info.get("marketCap"):
                        market_caps[symbol] = info["marketCap"]

                time.sleep(self.rate_limit_delay)

            except Exception as e:
                logger.warning(f"Failed to get market cap for {symbol}: {e}")

        return market_caps

    def fetch_batch_download(
            self,
            symbols: Sequence[str],
            start_date: date,
            end_date: date
    ) -> StockDataResult:
        """
        Fetch data using yfinance batch download (faster but less info).

        This method is faster but doesn't include market cap data.
        Use for supplementary data fetching only.

        Args:
            symbols: List of symbols
            start_date: Start date
            end_date: End date

        Returns:
            StockDataResult with price data only
        """
        result = StockDataResult()

        try:
            # Batch download
            data = yf.download(
                tickers=list(symbols),
                start=start_date.isoformat(),
                end=(end_date + timedelta(days=1)).isoformat(),
                auto_adjust=False,
                group_by='ticker',
                threads=True,
                progress=False
            )

            if data.empty:
                result.add_error("No data returned from batch download")
                return result

            # Process each symbol
            for symbol in symbols:
                try:
                    if len(symbols) > 1:
                        symbol_data = data[symbol]
                    else:
                        symbol_data = data

                    if symbol_data.empty:
                        result.symbols_failed += 1
                        continue

                    for idx, row in symbol_data.iterrows():
                        trade_date = idx.date() if hasattr(idx, 'date') else idx

                        if row.get("Close") is None or row["Close"] <= 0:
                            continue

                        # Note: No market cap data in batch download
                        daily_data = DailyStockData(
                            symbol=symbol,
                            date=trade_date,
                            open_price=row.get("Open"),
                            high_price=row.get("High"),
                            low_price=row.get("Low"),
                            close_price=row["Close"],
                            adjusted_close=row.get("Adj Close"),
                            volume=int(row.get("Volume", 0)) if row.get("Volume") else None,
                            market_cap=0  # Placeholder - needs separate fetch
                        )
                        result.daily_data.append(daily_data)

                    result.symbols_fetched += 1

                except Exception as e:
                    result.symbols_failed += 1
                    logger.warning(f"Error processing {symbol}: {e}")

        except Exception as e:
            result.add_error(f"Batch download failed: {str(e)}")
            logger.error(f"Batch download error: {e}")

        return result