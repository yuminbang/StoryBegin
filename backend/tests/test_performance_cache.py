"""
Tests for Performance Cache Service (D2)

测试：
- 内存缓存
- 向量缓存
- Token 预算管理
- 并行处理器
"""

import pytest
import os
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock

os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


class TestMemoryCache:
    """测试内存缓存"""

    def test_cache_set_get(self):
        """测试基本的存取"""
        from app.services.performance_cache import MemoryCache

        cache = MemoryCache(max_size=100)
        cache.set("key1", "value1")
        result = cache.get("key1")

        assert result == "value1"

    def test_cache_miss(self):
        """测试缓存未命中"""
        from app.services.performance_cache import MemoryCache

        cache = MemoryCache(max_size=100)
        result = cache.get("nonexistent")

        assert result is None

    def test_cache_ttl(self):
        """测试 TTL 过期"""
        from app.services.performance_cache import MemoryCache

        cache = MemoryCache(max_size=100, default_ttl=1)
        cache.set("key1", "value1")

        # 立即获取应该成功
        assert cache.get("key1") == "value1"

        # 等待过期
        import time
        time.sleep(1.5)

        # 过期后应该返回 None
        assert cache.get("key1") is None

    def test_cache_eviction(self):
        """测试 LRU 淘汰"""
        from app.services.performance_cache import MemoryCache

        cache = MemoryCache(max_size=3)

        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")

        # 访问 key1 和 key2
        cache.get("key1")
        cache.get("key2")

        # 添加新条目，应该淘汰 key3（最少使用）
        cache.set("key4", "value4")

        assert cache.get("key1") == "value1"
        assert cache.get("key2") == "value2"
        assert cache.get("key3") is None
        assert cache.get("key4") == "value4"

    def test_cache_delete(self):
        """测试删除"""
        from app.services.performance_cache import MemoryCache

        cache = MemoryCache(max_size=100)
        cache.set("key1", "value1")

        assert cache.delete("key1") is True
        assert cache.get("key1") is None
        assert cache.delete("nonexistent") is False

    def test_cache_clear(self):
        """测试清空"""
        from app.services.performance_cache import MemoryCache

        cache = MemoryCache(max_size=100)
        cache.set("key1", "value1")
        cache.set("key2", "value2")

        cache.clear()

        assert cache.get("key1") is None
        assert cache.get("key2") is None

    def test_cache_stats(self):
        """测试统计信息"""
        from app.services.performance_cache import MemoryCache

        cache = MemoryCache(max_size=100)

        cache.set("key1", "value1")
        cache.get("key1")  # hit
        cache.get("key1")  # hit
        cache.get("nonexistent")  # miss

        stats = cache.get_stats()

        assert stats["hits"] == 2
        assert stats["misses"] == 1
        assert stats["hit_rate"] == 2/3


class TestVectorCache:
    """测试向量缓存"""

    def test_vector_cache_set_get(self):
        """测试向量缓存存取"""
        from app.services.performance_cache import VectorCache

        cache = VectorCache()
        results = [{"id": "1", "content": "test", "score": 0.9}]

        cache.set("novel_1", "测试查询", "techniques", 5, results)

        cached = cache.get("novel_1", "测试查询", "techniques", 5)
        assert cached == results

    def test_vector_cache_different_params(self):
        """测试不同参数不同缓存"""
        from app.services.performance_cache import VectorCache

        cache = VectorCache()
        results1 = [{"id": "1"}]
        results2 = [{"id": "2"}]

        cache.set("novel_1", "查询1", "techniques", 5, results1)
        cache.set("novel_1", "查询2", "techniques", 5, results2)

        assert cache.get("novel_1", "查询1", "techniques", 5) == results1
        assert cache.get("novel_1", "查询2", "techniques", 5) == results2


class TestTokenBudgetManager:
    """测试 Token 预算管理"""

    def test_default_budgets(self):
        """测试默认预算"""
        from app.services.performance_cache import TokenBudgetManager

        manager = TokenBudgetManager()

        assert manager.get_budget("system_prompt") == 2000
        assert manager.get_budget("character_info") == 2000
        assert manager.get_budget("output_reserve") == 4000

    def test_set_budget(self):
        """测试设置预算"""
        from app.services.performance_cache import TokenBudgetManager

        manager = TokenBudgetManager()
        manager.set_budget("custom_section", 3000)

        assert manager.get_budget("custom_section") == 3000

    def test_record_usage(self):
        """测试记录使用"""
        from app.services.performance_cache import TokenBudgetManager

        manager = TokenBudgetManager()
        manager.record_usage("system_prompt", 1500)
        manager.record_usage("character_info", 2000)

        assert manager.get_usage("system_prompt") == 1500
        assert manager.get_total_used() == 3500

    def test_can_fit(self):
        """测试容量检查"""
        from app.services.performance_cache import TokenBudgetManager

        manager = TokenBudgetManager(max_context=10000)

        assert manager.can_fit("system_prompt", 1500) is True
        assert manager.can_fit("system_prompt", 5000) is False

    def test_allocate_for_chapter(self):
        """测试章节预算分配"""
        from app.services.performance_cache import TokenBudgetManager

        manager = TokenBudgetManager()
        allocation = manager.allocate_for_chapter(
            has_characters=True,
            has_world=True,
            has_techniques=True,
            has_materials=True
        )

        assert "system_prompt" in allocation
        assert "character_info" in allocation
        assert "world_setting" in allocation

    def test_get_report(self):
        """测试使用报告"""
        from app.services.performance_cache import TokenBudgetManager

        manager = TokenBudgetManager()
        manager.record_usage("system_prompt", 1000)
        manager.record_usage("character_info", 1500)

        report = manager.get_report()

        assert report["total_used"] == 2500
        assert report["max_context"] == 128000


class TestAsyncParallelProcessor:
    """测试并行处理器"""

    @pytest.mark.asyncio
    async def test_run_with_limit(self):
        """测试带限制执行"""
        from app.services.performance_cache import AsyncParallelProcessor

        processor = AsyncParallelProcessor(max_concurrency=2)

        async def test_func(x):
            await asyncio.sleep(0.1)
            return x * 2

        result = await processor.run_with_limit(test_func, 5)
        assert result == 10

    @pytest.mark.asyncio
    async def test_run_batch(self):
        """测试批量执行"""
        from app.services.performance_cache import AsyncParallelProcessor

        processor = AsyncParallelProcessor(max_concurrency=3)

        async def test_func(x):
            return x * 2

        results = await processor.run_batch(test_func, [1, 2, 3, 4, 5])

        assert len(results) == 5
        assert results == [2, 4, 6, 8, 10]

    @pytest.mark.asyncio
    async def test_run_with_timeout_success(self):
        """测试带超时执行（成功）"""
        from app.services.performance_cache import AsyncParallelProcessor

        processor = AsyncParallelProcessor()

        async def fast_func():
            return "done"

        result = await processor.run_with_timeout(fast_func, timeout=1.0)
        assert result == "done"

    @pytest.mark.asyncio
    async def test_run_with_timeout_failure(self):
        """测试带超时执行（超时）"""
        from app.services.performance_cache import AsyncParallelProcessor

        processor = AsyncParallelProcessor()

        async def slow_func():
            await asyncio.sleep(5)
            return "done"

        result = await processor.run_with_timeout(slow_func, timeout=0.5)
        assert result is None


class TestCacheDecorator:
    """测试缓存装饰器"""

    @pytest.mark.asyncio
    async def test_cached_decorator(self):
        """测试缓存装饰器"""
        from app.services.performance_cache import MemoryCache, cached

        cache = MemoryCache(max_size=100)
        call_count = 0

        @cached(cache, lambda x: f"test_{x}")
        async def expensive_func(x):
            nonlocal call_count
            call_count += 1
            return x * 2

        # 第一次调用
        result1 = await expensive_func(5)
        assert result1 == 10
        assert call_count == 1

        # 第二次调用应该使用缓存
        result2 = await expensive_func(5)
        assert result2 == 10
        assert call_count == 1  # 没有增加

        # 不同参数
        result3 = await expensive_func(10)
        assert result3 == 20
        assert call_count == 2


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])