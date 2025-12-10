#!/usr/bin/env python3
"""
Data Ingestion Script

Standalone script for running the stock data ingestion job.
This script must be run before using the API to build the index.

Usage:
    # Using Python directly
    python -m scripts.run_ingestion

    # With options
    python -m scripts.run_ingestion --days 45 --provider yahoo

    # Validate existing data only
    python -m scripts.run_ingestion --validate-only

    # Using Docker
    docker-compose --profile ingestion run --rm ingestion

    # Or run as standalone container
    docker-compose run --rm ingestion python -m scripts.run_ingestion --days 30

Examples:
    # Fetch last 30 trading days using Yahoo Finance
    python -m scripts.run_ingestion --days 30 --provider yahoo

    # Fetch specific symbols only
    python -m scripts.run_ingestion --symbols AAPL MSFT GOOGL

    # Check if data is sufficient for index building
    python -m scripts.run_ingestion --validate-only
"""

import os
import sys

# Ensure the project root is in the path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


def main():
    """Main entry point for the ingestion script."""
    from src.data_acquisition.ingestion_job import run_ingestion_cli
    run_ingestion_cli()


if __name__ == "__main__":
    main()