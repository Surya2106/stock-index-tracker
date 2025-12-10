# Stock Index Tracker

A backend service that tracks and manages a custom equal-weighted stock index comprising the top 100 US stocks by daily market capitalization.

## Overview

This application provides a RESTful API for building and tracking an equal-weighted stock index. The index:

- Comprises the **top 100 US stocks by market capitalization**
- Uses **equal weighting** (each stock has 1% weight)
- **Rebalances daily** based on market cap rankings
- Tracks **composition changes** (stocks entering/exiting)

### Equal-Weighted Index Principles

In an equal-weighted index:
1. Each stock has the same notional weight: `1/N` where `N = index size`
2. Daily index return = simple average of constituent returns
3. Index value starts at 100 and compounds daily
4. Rebalancing occurs daily based on market cap rankings

## Features

- ✅ **Dynamic Index Construction** at API runtime
- ✅ **RESTful APIs** for all operations
- ✅ **Redis Caching** for performance optimization
- ✅ **DuckDB** for efficient analytical queries
- ✅ **Excel Export** with professional formatting
- ✅ **Composition Change Tracking**
- ✅ **Docker Support** with docker-compose
- ✅ **Multiple Data Providers** (Yahoo Finance, Polygon.io)

## Quick Start

### Using Docker

```bash
# Clone the repository
git clone <repository-url>
cd stock-index-tracker

# Copy environment file
cp .env.example .env

# Start services
docker-compose up -d

# Run data ingestion
docker-compose --profile ingestion run --rm ingestion

# Documentation at http://localhost:8000/docs
```

### Build Index

```bash
# Build index for last 7 days
curl --location 'http://localhost:8000/build-index' \
--header 'Content-Type: application/json' \
--data '{"start_date": "2025-12-02", "end_date": "2025-12-09"}'
```

## Setup Instructions

### Local Development

#### Prerequisites

- Python 3.11+
- Redis (optional, for caching)

#### Installation

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env

# Start Redis (optional)
# Using Docker: docker run -d -p 6379:6379 redis:7-alpine

# Run data ingestion (required before API)
python -m scripts.run_ingestion --days 30

# Start the API server
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

### Docker Deployment

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f api

# Run ingestion job
docker-compose --profile ingestion run --rm ingestion

# Stop services
docker-compose down

# Stop and remove volumes
docker-compose down -v
```

## Running Data Acquisition

The data acquisition job must be run **before** using the API to build the index.

### Command Line Options

```bash
# Default: Fetch 30+ trading days using Yahoo Finance
python -m scripts.run_ingestion

# Specify number of days
python -m scripts.run_ingestion --days 45

# Use specific data provider
python -m scripts.run_ingestion --provider yahoo
python -m scripts.run_ingestion --provider polygon

# Fetch specific symbols only
python -m scripts.run_ingestion --symbols AAPL MSFT GOOGL AMZN

# Validate existing data
python -m scripts.run_ingestion --validate-only
```

### Using Docker

```bash
# Run ingestion with default settings
docker-compose --profile ingestion run --rm ingestion

# Run with specific options
docker-compose run --rm ingestion python -m scripts.run_ingestion --days 45
```

### Data Provider Comparison

| Feature | Yahoo Finance | Polygon.io |
|---------|--------------|------------|
| Cost | Free | Free tier (limited) |
| API Key | Not required | Required |
| Rate Limit | Aggressive | 5 calls/min (free) |
| Data Quality | Good | Excellent |
| Reliability | Unofficial | Official |
| **Recommended** | Development | Production |

## API Usage

### Build Index

```bash
# Build index for a date range
curl -X POST "http://localhost:8000/build-index" \
  -H "Content-Type: application/json" \
  -d '{
    "start_date": "2024-11-01",
    "end_date": "2024-11-30"
  }'
```

**Response:**
```json
{
  "success": true,
  "start_date": "2024-11-01",
  "end_date": "2024-11-29",
  "trading_days_processed": 20,
  "message": "Index built successfully for 20 trading days"
}
```

### Get Index Performance

```bash
curl --location 'http://localhost:8000/index-performance?start_date=2025-12-02&end_date=2025-12-08'
```

**Response:**
```json
{
    "start_date": "2025-12-02",
    "end_date": "2025-12-08",
    "total_return": 0.002384,
    "trading_days": 5,
    "performance": [
        {
            "date": "2025-12-02",
            "index_value": 100.0,
            "daily_return": null,
            "cumulative_return": null
        },
        {
            "date": "2025-12-03",
            "index_value": 100.8145,
            "daily_return": 0.008145,
            "cumulative_return": 0.008145
        },
        {
            "date": "2025-12-04",
            "index_value": 100.6489,
            "daily_return": -0.001642,
            "cumulative_return": 0.006489
        },
        {
            "date": "2025-12-05",
            "index_value": 100.8524,
            "daily_return": 0.002022,
            "cumulative_return": 0.008524
        },
        {
            "date": "2025-12-08",
            "index_value": 100.2384,
            "daily_return": -0.006088,
            "cumulative_return": 0.002384
        }
    ]
}
```

### Get Index Composition

```bash
curl --location 'http://localhost:8000/index-composition?date=2025-12-08'```

**Response:**
```json
{
    "date": "2025-12-08",
    "total_market_cap": 49862614822245.734,
    "num_constituents": 100,
    "constituents": [
        {
            "rank": 1,
            "symbol": "NVDA",
            "company_name": "NVIDIA Corporation",
            "market_cap": 4517585924301.147,
            "weight": 0.01,
            "close_price": 185.55
        }
    ]
}
```

### Get Composition Changes

```bash
curl --location 'http://localhost:8000/composition-changes?start_date=2025-12-02&end_date=2025-12-08'```

**Response:**
```json
{
    "start_date": "2025-12-02",
    "end_date": "2025-12-08",
    "total_changes": 8,
    "days_with_changes": 4,
    "changes": [
        {
            "date": "2025-12-03",
            "symbol": "SBUX",
            "company_name": "Starbucks Corporation",
            "change_type": "ENTERED",
            "previous_rank": null,
            "new_rank": 97,
            "market_cap": 99052781694.03076
        },
        {
            "date": "2025-12-03",
            "symbol": "CVS",
            "company_name": "CVS Health Corporation",
            "change_type": "EXITED",
            "previous_rank": 99,
            "new_rank": null,
            "market_cap": 98533352972.30045
        },
        {
            "date": "2025-12-04",
            "symbol": "CVS",
            "company_name": "CVS Health Corporation",
            "change_type": "ENTERED",
            "previous_rank": null,
            "new_rank": 100,
            "market_cap": 97428943223.75
        },
        {
            "date": "2025-12-04",
            "symbol": "SBUX",
            "company_name": "Starbucks Corporation",
            "change_type": "EXITED",
            "previous_rank": 97,
            "new_rank": null,
            "market_cap": 99052781694.03076
        },
        {
            "date": "2025-12-05",
            "symbol": "NKE",
            "company_name": "NIKE, Inc.",
            "change_type": "ENTERED",
            "previous_rank": null,
            "new_rank": 100,
            "market_cap": 97354342669.40251
        },
        {
            "date": "2025-12-05",
            "symbol": "CVS",
            "company_name": "CVS Health Corporation",
            "change_type": "EXITED",
            "previous_rank": 100,
            "new_rank": null,
            "market_cap": 97428943223.75
        },
        {
            "date": "2025-12-08",
            "symbol": "CVS",
            "company_name": "CVS Health Corporation",
            "change_type": "ENTERED",
            "previous_rank": null,
            "new_rank": 100,
            "market_cap": 97149666527.4498
        },
        {
            "date": "2025-12-08",
            "symbol": "NKE",
            "company_name": "NIKE, Inc.",
            "change_type": "EXITED",
            "previous_rank": 100,
            "new_rank": null,
            "market_cap": 97354342669.40251
        }
    ]
}
```

### Export Data

```bash
curl --location 'http://localhost:8000/export-data' \
--header 'Content-Type: application/json' \
--data '{"start_date": "2025-12-02", "end_date": "2025-12-08"}'
```

**Response:**
```json
{
    "success": true,
    "file_path": "/app/exports/index_export_2025-12-02_2025-12-08_20251210_195405.xlsx",
    "file_name": "index_export_2025-12-02_2025-12-08_20251210_195405.xlsx",
    "file_size_bytes": 39228,
    "sheets_included": [
        "Summary",
        "Performance",
        "Compositions",
        "Changes"
    ],
    "download_url": "/downloads/index_export_2025-12-02_2025-12-08_20251210_195405.xlsx"
}
```

## Database Schema

### Tables

#### stock_metadata
| Column | Type | Description |
|--------|------|-------------|
| symbol | VARCHAR | Primary key, stock ticker |
| company_name | VARCHAR | Company name |
| sector | VARCHAR | Business sector |
| industry | VARCHAR | Industry classification |
| exchange | VARCHAR | Stock exchange |

#### daily_stock_data
| Column | Type | Description |
|--------|------|-------------|
| symbol | VARCHAR | Stock ticker |
| date | DATE | Trading date |
| close_price | DOUBLE | Closing price |
| market_cap | DOUBLE | Market capitalization |
| volume | BIGINT | Trading volume |

#### index_compositions
| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Composition date |
| symbol | VARCHAR | Stock ticker |
| market_cap_rank | INTEGER | Rank by market cap (1-100) |
| weight | DOUBLE | Portfolio weight |
| close_price | DOUBLE | Closing price |

#### index_performance
| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Trading date |
| index_value | DOUBLE | Index level (starts at 100) |
| daily_return | DOUBLE | Daily return percentage |
| cumulative_return | DOUBLE | Cumulative return |

#### composition_changes
| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Change date |
| symbol | VARCHAR | Stock ticker |
| change_type | VARCHAR | ENTERED or EXITED |
| previous_rank | INTEGER | Rank before change |
| new_rank | INTEGER | Rank after change |

## Production Improvements

### Recommended Enhancements

1. **Data Pipeline**
   - Use Apache Airflow for scheduled data ingestion
   - Implement incremental updates instead of full refreshes
   - Add data quality checks and anomaly detection

2. **Scalability**
   - Migrate to PostgreSQL for better concurrency
   - Use connection pooling (e.g., PgBouncer)
   - Implement read replicas for query scaling

3. **Caching**
   - Implement cache warming on startup
   - Use Redis Cluster for high availability
   - Add cache versioning for invalidation

4. **Monitoring**
   - Add Prometheus metrics export
   - Implement distributed tracing (Jaeger/Zipkin)
   - Set up alerting for data freshness

5. **Security**
   - Add API authentication (JWT/OAuth2)
   - Implement rate limiting
   - Enable HTTPS with proper certificates
   - Add input validation and sanitization

6. **Performance**
   - Add database indexes based on query patterns
   - Implement query result pagination
   - Use async database operations

7. **Deployment**
   - Kubernetes deployment with HPA
   - Blue-green deployment strategy
   - Database migration versioning (Alembic)

8. **Testing**
   - Add unit tests for all services
   - Integration tests for API endpoints
   - Performance benchmarks
   - Data validation tests