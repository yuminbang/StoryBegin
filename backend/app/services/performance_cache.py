"""
Performance Cache Service - 性能缓存服务

实现：
- 热点数据内存缓存
- 向量检索结果缓存
- Token 预算精细控制
- 异步并行处理优化
"""

import os
import logging
import asyncio
import time
from typing import Optional, Dict, Any, List, Callable, TypeVar, Generic
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from functools import wraps
import hashlib
import json

logger = logging.getLogger(__name__)

T = TypeVar('T')


@dataclass
class CacheEntry(Generic[T]):
    """缓存条目"""
    key: str
    value: T
    created_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    hits: int = 0
    size_bytes: int = 0

    @property
    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return datetime.now() > self.expires_at

    @property
    def age_seconds(self) -> float:
        return (datetime.now() - self.created_at).total_seconds()


class MemoryCache(Generic[T]):
    """
    内存缓存

    支持：
    - TTL 过期
    - LRU 淘汰
    - 大小限制
    - 统计信息
    """

    def __init__(
        self,
        max_size: int = 1000,
        default_ttl: int = 3600,  # 1小时
        max_memory_mb: int = 100
    ):
        self._cache: Dict[str, CacheEntry[T]] = {}
        self._max_size = max_size
        self._default_ttl = default_ttl
        self._max_memory_bytes = max_memory_mb * 1024 * 1024
        self._current_memory = 0

        # 统计
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def get(self, key: str) -> Optional[T]:
        """获取缓存"""
        entry = self._cache.get(key)

        if entry is None:
            self._misses += 1
            return None

        if entry.is_expired:
            self._delete_entry(key)
            self._misses += 1
            return None

        entry.hits += 1
        self._hits += 1
        return entry.value

    def set(
        self,
        key: str,
        value: T,
        ttl: Optional[int] = None,
        size_bytes: int = 0
    ):
        """设置缓存"""
        # 检查是否需要淘汰
        self._evict_if_needed(size_bytes)

        expires_at = None
        if ttl is not None or self._default_ttl > 0:
            actual_ttl = ttl if ttl is not None else self._default_ttl
            expires_at = datetime.now() + timedelta(seconds=actual_ttl)

        # 删除旧条目（如果存在）
        if key in self._cache:
            self._delete_entry(key)

        # 创建新条目
        entry = CacheEntry(
            key=key,
            value=value,
            expires_at=expires_at,
            size_bytes=size_bytes
        )

        self._cache[key] = entry
        self._current_memory += size_bytes

    def delete(self, key: str) -> bool:
        """删除缓存"""
        if key in self._cache:
            self._delete_entry(key)
            return True
        return False

    def _delete_entry(self, key: str):
        """删除条目并更新内存计数"""
        entry = self._cache.pop(key, None)
        if entry:
            self._current_memory -= entry.size_bytes

    def _evict_if_needed(self, incoming_size: int = 0):
        """淘汰策略"""
        # 按大小淘汰
        while (self._current_memory + incoming_size > self._max_memory_bytes
               and self._cache):
            self._evict_lru()

        # 按数量淘汰
        while len(self._cache) >= self._max_size:
            self._evict_lru()

    def _evict_lru(self):
        """LRU 淘汰"""
        if not self._cache:
            return

        # 找到最少使用的条目
        lru_key = min(self._cache.keys(), key=lambda k: self._cache[k].hits)
        self._delete_entry(lru_key)
        self._evictions += 1

    def clear(self):
        """清空缓存"""
        self._cache.clear()
        self._current_memory = 0

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total_requests = self._hits + self._misses
        hit_rate = self._hits / total_requests if total_requests > 0 else 0

        return {
            "size": len(self._cache),
            "max_size": self._max_size,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": hit_rate,
            "evictions": self._evictions,
            "memory_mb": self._current_memory / (1024 * 1024),
            "max_memory_mb": self._max_memory_bytes / (1024 * 1024)
        }


class VectorCache:
    """
    向量检索结果缓存

    缓存语义检索结果，减少重复计算
    """

    def __init__(self, cache: Optional[MemoryCache] = None):
        self._cache = cache or MemoryCache(max_size=500, default_ttl=1800)  # 30分钟

    def _make_key(
        self,
        novel_id: str,
        query: str,
        collection: str,
        top_k: int
    ) -> str:
        """生成缓存键"""
        content = f"{novel_id}:{collection}:{query}:{top_k}"
        return hashlib.md5(content.encode()).hexdigest()

    def get(
        self,
        novel_id: str,
        query: str,
        collection: str,
        top_k: int
    ) -> Optional[List[Dict]]:
        """获取缓存结果"""
        key = self._make_key(novel_id, query, collection, top_k)
        return self._cache.get(key)

    def set(
        self,
        novel_id: str,
        query: str,
        collection: str,
        top_k: int,
        results: List[Dict]
    ):
        """设置缓存结果"""
        key = self._make_key(novel_id, query, collection, top_k)
        # 估算大小
        size = len(json.dumps(results, ensure_ascii=False).encode())
        self._cache.set(key, results, size_bytes=size)

    def get_stats(self) -> Dict[str, Any]:
        return self._cache.get_stats()


class TokenBudgetManager:
    """
    Token 预算管理器

    精细控制各部分的 Token 分配
    """

    # 默认预算分配（基于 128k 上下文）
    DEFAULT_BUDGETS = {
        "system_prompt": 2000,
        "style_profile": 1500,
        "character_info": 2000,
        "world_setting": 1500,
        "plot_context": 2000,
        "techniques": 1000,
        "materials": 1000,
        "foreshadow": 500,
        "chapter_outline": 1000,
        "user_input": 500,
        "output_reserve": 4000
    }

    def __init__(
        self,
        max_context: int = 128000,
        budgets: Optional[Dict[str, int]] = None
    ):
        self.max_context = max_context
        self.budgets = {**self.DEFAULT_BUDGETS, **(budgets or {})}
        self._usage: Dict[str, int] = {}

    def get_budget(self, section: str) -> int:
        """获取分区预算"""
        return self.budgets.get(section, 500)

    def set_budget(self, section: str, tokens: int):
        """设置分区预算"""
        self.budgets[section] = tokens

    def record_usage(self, section: str, actual: int):
        """记录实际使用"""
        self._usage[section] = actual

    def get_usage(self, section: str) -> int:
        """获取使用量"""
        return self._usage.get(section, 0)

    def get_total_used(self) -> int:
        """获取总使用量"""
        return sum(self._usage.values())

    def get_remaining(self) -> int:
        """获取剩余预算"""
        return self.max_context - self.get_total_used()

    def can_fit(self, section: str, tokens: int) -> bool:
        """检查是否可以容纳"""
        remaining = self.get_remaining()
        budget = self.get_budget(section)
        return tokens <= min(remaining, budget)

    def truncate_to_budget(self, section: str, content: str, tokenizer=None) -> str:
        """截断内容以适应预算"""
        budget = self.get_budget(section)

        # 简单估算（平均每字符约 0.5 token）
        estimated_tokens = len(content) // 2

        if estimated_tokens <= budget:
            return content

        # 截断
        max_chars = budget * 2
        return content[:max_chars] + "..."

    def allocate_for_chapter(
        self,
        has_characters: bool = True,
        has_world: bool = True,
        has_techniques: bool = True,
        has_materials: bool = True
    ) -> Dict[str, int]:
        """为章节写作分配预算"""
        allocation = {
            "system_prompt": self.get_budget("system_prompt"),
            "style_profile": self.get_budget("style_profile"),
            "chapter_outline": self.get_budget("chapter_outline"),
            "user_input": self.get_budget("user_input"),
            "output_reserve": self.get_budget("output_reserve")
        }

        # 根据实际情况分配
        if has_characters:
            allocation["character_info"] = self.get_budget("character_info")
        if has_world:
            allocation["world_setting"] = self.get_budget("world_setting")
        if has_techniques:
            allocation["techniques"] = self.get_budget("techniques")
        if has_materials:
            allocation["materials"] = self.get_budget("materials")

        allocation["plot_context"] = self.get_budget("plot_context")
        allocation["foreshadow"] = self.get_budget("foreshadow")

        return allocation

    def get_report(self) -> Dict[str, Any]:
        """获取使用报告"""
        return {
            "max_context": self.max_context,
            "budgets": self.budgets,
            "usage": self._usage,
            "total_used": self.get_total_used(),
            "remaining": self.get_remaining(),
            "utilization": self.get_total_used() / self.max_context
        }


class AsyncParallelProcessor:
    """
    异步并行处理器

    优化并行执行多个异步任务
    """

    def __init__(self, max_concurrency: int = 5):
        self.max_concurrency = max_concurrency
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def run_with_limit(
        self,
        func: Callable,
        *args,
        **kwargs
    ):
        """带并发限制执行"""
        async with self._semaphore:
            return await func(*args, **kwargs)

    async def run_batch(
        self,
        func: Callable,
        items: List[Any],
        *args,
        **kwargs
    ) -> List[Any]:
        """批量并行执行"""
        tasks = [
            self.run_with_limit(func, item, *args, **kwargs)
            for item in items
        ]
        return await asyncio.gather(*tasks, return_exceptions=True)

    async def run_with_timeout(
        self,
        func: Callable,
        timeout: float,
        *args,
        **kwargs
    ) -> Any:
        """带超时执行"""
        try:
            return await asyncio.wait_for(
                func(*args, **kwargs),
                timeout=timeout
            )
        except asyncio.TimeoutError:
            logger.warning(f"Function {func.__name__} timed out after {timeout}s")
            return None


def cached(
    cache: MemoryCache,
    key_func: Optional[Callable] = None,
    ttl: Optional[int] = None
):
    """
    缓存装饰器

    Usage:
        @cached(my_cache, lambda x: f"key_{x}")
        async def expensive_func(x):
            ...
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 生成缓存键
            if key_func:
                key = key_func(*args, **kwargs)
            else:
                key = f"{func.__name__}:{hash(str(args) + str(kwargs))}"

            # 尝试获取缓存
            cached_result = cache.get(key)
            if cached_result is not None:
                return cached_result

            # 执行函数
            result = await func(*args, **kwargs)

            # 缓存结果
            cache.set(key, result, ttl=ttl)

            return result
        return wrapper
    return decorator


# 全局缓存实例
_memory_cache = MemoryCache(max_size=2000, default_ttl=3600)
_vector_cache = VectorCache()
_token_budget = TokenBudgetManager()
_parallel_processor = AsyncParallelProcessor(max_concurrency=5)


def get_memory_cache() -> MemoryCache:
    return _memory_cache


def get_vector_cache() -> VectorCache:
    return _vector_cache


def get_token_budget() -> TokenBudgetManager:
    return _token_budget


def get_parallel_processor() -> AsyncParallelProcessor:
    return _parallel_processor