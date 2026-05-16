"""
Tests for Vector Store Service (B1)

测试 ChromaDB 向量数据库：
- 初始化
- 向量入库
- 语义检索
- novel_id 隔离
"""

import pytest
import os
import asyncio
import tempfile
import shutil

# 设置测试环境
os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


@pytest.fixture(scope="function")
def isolated_vector_store():
    """创建隔离的向量存储环境"""
    from app.services.vector_store import VectorStoreService

    # 重置单例
    VectorStoreService.reset_instance()

    # 创建临时目录
    temp_dir = tempfile.mkdtemp()
    os.environ["CHROMA_PERSIST_DIR"] = temp_dir

    yield temp_dir

    # 清理
    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir, ignore_errors=True)

    # 再次重置单例
    VectorStoreService.reset_instance()


class TestVectorStoreService:
    """测试 VectorStoreService"""

    @pytest.mark.asyncio
    async def test_initialize(self, isolated_vector_store):
        """测试初始化"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        assert service._initialized is True
        assert service._client is not None
        assert len(service._collections) == 6

    @pytest.mark.asyncio
    async def test_add_chapter_summary(self, isolated_vector_store):
        """测试添加章节摘要"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        result = await service.add_chapter_summary(
            novel_id="test_novel_1",
            chapter_id="chapter_1",
            chapter_number=1,
            title="第一章",
            summary="林逸在出租屋里开发AI助手，意外发现了跨国科技阴谋。"
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_add_plot_thread(self, isolated_vector_store):
        """测试添加伏笔条目"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        result = await service.add_plot_thread(
            novel_id="test_novel_1",
            thread_id="thread_1",
            title="神秘的投资人",
            description="王总天使投资人背后似乎有不可告人的秘密",
            status="open",
            importance="high"
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_add_technique(self, isolated_vector_store):
        """测试添加技巧条目"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        result = await service.add_technique(
            novel_id="test_novel_1",
            technique_id="tech_1",
            name="多视角叙事",
            description="通过不同角色的视角展现同一事件，增强故事层次感",
            tags=["叙事", "视角"],
            applicable_scenarios="需要增强故事深度时"
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_add_material(self, isolated_vector_store):
        """测试添加素材片段"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        result = await service.add_material(
            novel_id="test_novel_1",
            material_id="mat_1",
            content="月光如水，倾泻在古老的城市上空，为每一座建筑镀上一层银色的光芒。",
            category="描写",
            tags=["环境", "月光", "城市"]
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_add_character_profile(self, isolated_vector_store):
        """测试添加角色档案"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        result = await service.add_character_profile(
            novel_id="test_novel_1",
            character_id="char_1",
            name="林逸",
            role="主角",
            description="24岁，刚毕业的大学生，对AI技术有独特理解，性格内向但执着。"
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_add_world_setting(self, isolated_vector_store):
        """测试添加世界观条目"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        result = await service.add_world_setting(
            novel_id="test_novel_1",
            entry_id="world_1",
            title="AI助手系统",
            content="玉米棒AI助手是林逸开发的核心产品，具有自然语言理解和代码生成能力。",
            category="科技设定"
        )
        assert result is True


class TestVectorStoreSearch:
    """测试向量检索"""

    @pytest.mark.asyncio
    async def test_search_chapter_summaries(self, isolated_vector_store):
        """测试检索章节摘要"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        # 先添加数据
        await service.add_chapter_summary(
            novel_id="search_novel",
            chapter_id="ch1",
            chapter_number=1,
            title="林逸的开发之路",
            summary="林逸在出租屋里日夜开发AI助手，遇到了很多技术难题。"
        )

        results = await service.search_chapter_summaries(
            novel_id="search_novel",
            query="开发AI",
            n_results=2
        )

        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_search_techniques(self, isolated_vector_store):
        """测试检索技巧"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        await service.add_technique(
            novel_id="search_novel",
            technique_id="tech1",
            name="场景描写技巧",
            description="通过五感描写增强场景的真实感和代入感",
            tags=["描写", "场景"],
            applicable_scenarios="需要增强环境氛围时"
        )

        results = await service.search_techniques(
            novel_id="search_novel",
            query="如何描写场景",
            n_results=2
        )

        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_search_with_no_match(self, isolated_vector_store):
        """测试无匹配结果的检索"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        results = await service.search_chapter_summaries(
            novel_id="nonexistent_novel",
            query="外星人入侵地球",
            n_results=2
        )
        assert isinstance(results, list)


class TestNovelIdIsolation:
    """测试 novel_id 隔离"""

    @pytest.mark.asyncio
    async def test_isolation(self, isolated_vector_store):
        """测试数据隔离"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        # 为两个不同小说添加数据
        await service.add_chapter_summary(
            novel_id="novel_A",
            chapter_id="chA1",
            chapter_number=1,
            title="小说A第一章",
            summary="这是小说A的内容，关于武侠世界。"
        )

        await service.add_chapter_summary(
            novel_id="novel_B",
            chapter_id="chB1",
            chapter_number=1,
            title="小说B第一章",
            summary="这是小说B的内容，关于科幻世界。"
        )

        # 搜索小说A的数据
        results_A = await service.search_chapter_summaries(
            novel_id="novel_A",
            query="内容",
            n_results=5
        )

        # 搜索小说B的数据
        results_B = await service.search_chapter_summaries(
            novel_id="novel_B",
            query="内容",
            n_results=5
        )

        # 小说A的结果不应包含小说B的内容
        for r in results_A:
            assert r["metadata"].get("novel_id") == "novel_A"

        # 小说B的结果不应包含小说A的内容
        for r in results_B:
            assert r["metadata"].get("novel_id") == "novel_B"

    @pytest.mark.asyncio
    async def test_delete_by_novel(self, isolated_vector_store):
        """测试删除小说数据"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        await service.add_chapter_summary(
            novel_id="delete_novel",
            chapter_id="ch1",
            chapter_number=1,
            title="测试章节",
            summary="测试内容"
        )

        await service.delete_by_novel("delete_novel")

        # 小说数据应该被删除
        results = await service.search_chapter_summaries(
            novel_id="delete_novel",
            query="内容",
            n_results=5
        )

        assert len(results) == 0


class TestVectorStoreStats:
    """测试向量库统计"""

    @pytest.mark.asyncio
    async def test_get_stats(self, isolated_vector_store):
        """测试获取统计"""
        from app.services.vector_store import VectorStoreService

        service = VectorStoreService()
        await service.initialize()

        await service.add_chapter_summary(
            novel_id="stats_novel",
            chapter_id="ch1",
            chapter_number=1,
            title="测试章节",
            summary="测试内容"
        )

        stats = await service.get_stats(novel_id="stats_novel")

        assert "chapter_summaries" in stats
        assert stats["chapter_summaries"] >= 1


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])