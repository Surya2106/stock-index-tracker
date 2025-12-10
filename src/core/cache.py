"""
Cache Management Module

This module handles Redis caching operations for the Stock Index Tracker.
Implements the Strategy pattern for cache key generation and the
Decorator pattern for cache-aside logic.

Cache Key Patterns:
    - index:performance:{start_date}:{end_date}
    - index:composition:{date}
    - index:changes:{start_date}:{end_date}
"""
from __future__ import annotations

import json
import hashlib
from datetime import date, datetime
from functools import lru_cache, wraps
from typing import Any, Callable, TypeVar

import redis
from loguru import logger

from config.settings import get_settings
from src.core.exceptions import CacheError

# Type variable for generic cache decorator
T = TypeVar("T")


class CacheManager:
    """
    Manages Redis cache operations with automatic serialization.

    This class provides a high-level interface for caching operations,
    including automatic JSON serialization/deserialization and TTL management.

    Attributes:
        client: Redis client instance
        default_ttl: Default time-to-live for cached items in seconds
        prefix: Prefix for all cache keys
    """

    _instance: "CacheManager | None" = None

    def __new__(cls) -> "CacheManager":
        """Implement Singleton pattern."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize the cache manager with Redis connection."""
        if self._initialized:
            return

        settings = get_settings()
        self.default_ttl = settings.redis_cache_ttl
        self.prefix = "stock_index"
        self._connected = False

        try:
            self.client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=settings.redis_db,
                password=settings.redis_password or None,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True,
            )
            # Test connection
            self.client.ping()
            self._connected = True
            logger.info(f"Redis connected at {settings.redis_host}:{settings.redis_port}")
        except redis.ConnectionError as e:
            logger.warning(f"Redis connection failed: {e}. Caching disabled.")
            self.client = None
            self._connected = False

        self._initialized = True

    @property
    def is_connected(self) -> bool:
        """Check if Redis is connected."""
        if not self._connected or self.client is None:
            return False
        try:
            self.client.ping()
            return True
        except (redis.ConnectionError, redis.TimeoutError):
            self._connected = False
            return False

    def _make_key(self, *parts: str) -> str:
        """
        Generate a cache key with prefix.

        Args:
            *parts: Key parts to join

        Returns:
            Prefixed cache key
        """
        return f"{self.prefix}:{':'.join(str(p) for p in parts)}"

    def _serialize(self, value: Any) -> str:
        """
        Serialize a value to JSON string.

        Handles special types like dates and datetimes.
        """

        def default_serializer(obj):
            if isinstance(obj, (date, datetime)):
                return obj.isoformat()
            if hasattr(obj, "__dict__"):
                return obj.__dict__
            raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

        return json.dumps(value, default=default_serializer)

    def _deserialize(self, value: str) -> Any:
        """Deserialize a JSON string to Python object."""
        return json.loads(value)

    def get(self, key: str) -> Any | None:
        """
        Get a value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None if not found/expired
        """
        if not self.is_connected:
            return None

        try:
            full_key = self._make_key(key)
            value = self.client.get(full_key)
            if value:
                logger.debug(f"Cache HIT: {key}")
                return self._deserialize(value)
            logger.debug(f"Cache MISS: {key}")
            return None
        except (redis.RedisError, json.JSONDecodeError) as e:
            logger.warning(f"Cache get error for {key}: {e}")
            return None

    def set(
            self,
            key: str,
            value: Any,
            ttl: int | None = None
    ) -> bool:
        """
        Set a value in cache.

        Args:
            key: Cache key
            value: Value to cache
            ttl: Time-to-live in seconds (uses default if not provided)

        Returns:
            True if successful, False otherwise
        """
        if not self.is_connected:
            return False

        try:
            full_key = self._make_key(key)
            serialized = self._serialize(value)
            ttl = ttl or self.default_ttl
            self.client.setex(full_key, ttl, serialized)
            logger.debug(f"Cache SET: {key} (TTL: {ttl}s)")
            return True
        except (redis.RedisError, TypeError) as e:
            logger.warning(f"Cache set error for {key}: {e}")
            return False

    def delete(self, key: str) -> bool:
        """
        Delete a value from cache.

        Args:
            key: Cache key

        Returns:
            True if deleted, False otherwise
        """
        if not self.is_connected:
            return False

        try:
            full_key = self._make_key(key)
            result = self.client.delete(full_key)
            logger.debug(f"Cache DELETE: {key}")
            return result > 0
        except redis.RedisError as e:
            logger.warning(f"Cache delete error for {key}: {e}")
            return False

    def delete_pattern(self, pattern: str) -> int:
        """
        Delete all keys matching a pattern.

        Args:
            pattern: Key pattern (e.g., "performance:*")

        Returns:
            Number of keys deleted
        """
        if not self.is_connected:
            return 0

        try:
            full_pattern = self._make_key(pattern)
            keys = self.client.keys(full_pattern)
            if keys:
                deleted = self.client.delete(*keys)
                logger.debug(f"Cache DELETE PATTERN: {pattern} ({deleted} keys)")
                return deleted
            return 0
        except redis.RedisError as e:
            logger.warning(f"Cache delete pattern error for {pattern}: {e}")
            return 0

    def invalidate_index_cache(self) -> int:
        """
        Invalidate all index-related cache entries.

        Returns:
            Number of keys invalidated
        """
        patterns = ["performance:*", "composition:*", "changes:*"]
        total = 0
        for pattern in patterns:
            total += self.delete_pattern(pattern)
        logger.info(f"Invalidated {total} cache entries")
        return total

    def exists(self, key: str) -> bool:
        """Check if a key exists in cache."""
        if not self.is_connected:
            return False

        try:
            full_key = self._make_key(key)
            return self.client.exists(full_key) > 0
        except redis.RedisError:
            return False

    def get_ttl(self, key: str) -> int:
        """Get remaining TTL for a key in seconds."""
        if not self.is_connected:
            return -2

        try:
            full_key = self._make_key(key)
            return self.client.ttl(full_key)
        except redis.RedisError:
            return -2

    # Cache key generators for specific data types
    @staticmethod
    def performance_key(start_date: str, end_date: str) -> str:
        """Generate cache key for index performance."""
        return f"performance:{start_date}:{end_date}"

    @staticmethod
    def composition_key(date_str: str) -> str:
        """Generate cache key for index composition."""
        return f"composition:{date_str}"

    @staticmethod
    def changes_key(start_date: str, end_date: str) -> str:
        """Generate cache key for composition changes."""
        return f"changes:{start_date}:{end_date}"

    def close(self) -> None:
        """Close the Redis connection."""
        if self.client:
            self.client.close()
            self._connected = False
            logger.info("Redis connection closed")


def cached(
        key_func: Callable[..., str],
        ttl: int | None = None
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """
    Decorator for caching function results.

    Implements the cache-aside pattern: check cache first, if miss,
    execute function and cache the result.

    Args:
        key_func: Function to generate cache key from arguments
        ttl: Cache TTL in seconds

    Returns:
        Decorated function with caching

    Example:
        @cached(lambda start, end: f"performance:{start}:{end}")
        def get_performance(start_date: str, end_date: str) -> dict:
            # Expensive computation here
            return result
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            cache = get_cache_manager()

            # Generate cache key
            cache_key = key_func(*args, **kwargs)

            # Try to get from cache
            cached_value = cache.get(cache_key)
            if cached_value is not None:
                return cached_value

            # Cache miss - execute function
            result = func(*args, **kwargs)

            # Store in cache
            cache.set(cache_key, result, ttl)

            return result

        return wrapper

    return decorator


@lru_cache
def get_cache_manager() -> CacheManager:
    """
    Get the singleton cache manager instance.

    Returns:
        CacheManager: The singleton instance
    """
    return CacheManager()


def get_cache_dependency() -> CacheManager:
    """FastAPI dependency injection function."""
    return get_cache_manager()