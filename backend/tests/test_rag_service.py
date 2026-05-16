"""
Tests for RAG Service (B2)

测试 RAG 检索服务：
- SQL 精确查询通道
- 语义检索通道
- 滑动窗口通道
- 上下文构建
"""

import pytest
import os
import asyncio
import tempfile
import shutil
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

# 设置测试环境
os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


@pytest.fixture(scope="function")
def temp_chroma_dir():
    """创建临时 ChromaDB 目录"""
    temp_dir = tempfile.mkdtemp()
    os.environ["CHROMA_PERSIST_DIR"] = temp_dir
    yield temp_dir
    # 清理
    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def mock_db_session():
    """创建模拟数据库会话"""
    session = Mock()
    return session


@pytest.fixture
def mock_novel():
    """创建模拟小说对象"""
    novel = Mock()
    novel.id = "test_novel_1"
    novel.title = "玉米棒爱吃牛角包"
    novel.synopsis = "一个关于美食与爱情的故事"
    novel.genres = ["都市", "美食"]
    novel.expected_word_count = 100000
    novel.outline = Mock()
    novel.outline.text = "第一章：相遇..."
    return novel


@pytest.fixture
def mock_character():
    """创建模拟角色对象"""
    character = Mock()
    character.id = "char_1"
    character.name = "林逸"
    character.role = "主角"
    character.gender = "男"
    character.initial_age = 24
    character.current_age = 24
    character.faction = None
    character.description = "热爱美食的年轻人"
    character.aliases = ["小林"]
    return character


@pytest.fixture
def mock_volume():
    """创建模拟卷对象"""
    volume = Mock()
    volume.id = "volume_1"
    volume.novel_id = "test_novel_1"
    volume.name = "第一卷"
    volume.order = 1
    return volume


@pytest.fixture
def mock_chapter():
    """创建模拟章节对象"""
    chapter = Mock()
    chapter.id = "chapter_1"
    chapter.volume_id = "volume_1"
    chapter.title = "第一章"
    chapter.order = 1
    chapter.content = "林逸第一次吃到牛角包..."
    chapter.summary = "林逸在面包店遇到了玉米棒"
    chapter.word_count = 2000
    return chapter


class TestRAGServiceSQLQuery:
    """测试 SQL 精确查询通道"""

    @pytest.mark.asyncio
    async def test_sql_query_characters(self, temp_chroma_dir, mock_db_session, mock_character):
        """测试角色查询"""
        from app.services.rag_service import RAGService

        # 设置模拟返回
        mock_db_session.query.return_value.filter.return_value.all.return_value = [mock_character]

        rag = RAGService(mock_db_session, "test_novel_1")
        result = await rag.sql_query_characters()

        assert len(result) == 1
        assert result[0]["name"] == "林逸"
        assert result[0]["role"] == "主角"

    @pytest.mark.asyncio
    async def test_sql_query_characters_by_role(self, temp_chroma_dir, mock_db_session, mock_character):
        """测试按角色类型查询"""
        from app.services.rag_service import RAGService

        mock_db_session.query.return_value.filter.return_value.filter.return_value.all.return_value = [mock_character]

        rag = RAGService(mock_db_session, "test_novel_1")
        result = await rag.sql_query_characters(roles=["主角"])

        assert len(result) == 1
        assert result[0]["role"] == "主角"

    @pytest.mark.asyncio
    async def test_sql_query_plot_threads(self, temp_chroma_dir, mock_db_session):
        """测试伏笔查询"""
        from app.services.rag_service import RAGService

        # 创建模拟伏笔
        mock_thread = Mock()
        mock_thread.id = "thread_1"
        mock_thread.title = "神秘投资人"
        mock_thread.description = "王总背后的秘密"
        mock_thread.status = "open"
        mock_thread.importance = "high"
        mock_thread.created_chapter_number = 1
        mock_thread.target_chapter_number = None
        mock_thread.resolved_chapter_number = None
        mock_thread.status_history = []

        mock_db_session.query.return_value.filter.return_value.filter.return_value.all.return_value = [mock_thread]

        rag = RAGService(mock_db_session, "test_novel_1")
        result = await rag.sql_query_plot_threads(statuses=["open"])

        assert len(result) == 1
        assert result[0]["title"] == "神秘投资人"
        assert result[0]["status"] == "open"

    @pytest.mark.asyncio
    async def test_sql_query_world_settings(self, temp_chroma_dir, mock_db_session):
        """测试世界观设定查询"""
        from app.services.rag_service import RAGService
        from app.models.world import WorldCategory, WorldEntry

        # 创建模拟分类
        mock_category = Mock()
        mock_category.id = "cat_1"
        mock_category.name = "科技设定"
        mock_category.novel_id = "test_novel_1"

        # 创建模拟条目
        mock_entry = Mock()
        mock_entry.id = "entry_1"
        mock_entry.title = "AI助手系统"
        mock_entry.content = "林逸开发的核心产品"
        mock_entry.category_id = "cat_1"
        mock_entry.tags = ["科技"]

        # 设置复杂的查询链
        call_count = [0]

        def query_side_effect(model):
            call_count[0] += 1
            mock_result = Mock()

            if model == WorldCategory:
                # 第一次查询: WorldCategory
                mock_result.filter.return_value.all.return_value = [mock_category]
                return mock_result
            elif model == WorldEntry:
                # 第二次查询: WorldEntry
                mock_result.filter.return_value.all.return_value = [mock_entry]
                return mock_result
            return mock_result

        mock_db_session.query.side_effect = query_side_effect

        rag = RAGService(mock_db_session, "test_novel_1")
        result = await rag.sql_query_world_settings()

        assert len(result) == 1
        assert result[0]["title"] == "AI助手系统"
        assert result[0]["category"] == "科技设定"

    @pytest.mark.asyncio
    async def test_sql_query_canon(self, temp_chroma_dir, mock_db_session, mock_novel, mock_character):
        """测试获取完整 Canon"""
        from app.services.rag_service import RAGService

        # 设置小说查询
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_novel

        # 设置角色查询 - 需要为不同的查询设置不同的返回
        def mock_query_side_effect(*args, **kwargs):
            mock_result = Mock()
            # 根据 filter 的参数判断是哪个查询
            mock_result.filter.return_value.all.return_value = [mock_character]
            mock_result.filter.return_value.filter.return_value.all.return_value = []
            mock_result.filter.return_value.first.return_value = mock_novel
            return mock_result

        mock_db_session.query.side_effect = mock_query_side_effect

        rag = RAGService(mock_db_session, "test_novel_1")

        # 由于 sql_query_canon 内部会调用其他方法，这里用 patch 来简化测试
        with patch.object(rag, 'sql_query_characters', return_value=[{
            "id": "char_1",
            "name": "林逸",
            "role": "主角",
            "gender": "男",
            "initial_age": 24,
            "current_age": 24,
            "faction": None,
            "description": "热爱美食的年轻人",
            "aliases": ["小林"]
        }]):
            with patch.object(rag, 'sql_query_world_settings', return_value=[]):
                with patch.object(rag, 'sql_query_plot_threads', return_value=[]):
                    result = await rag.sql_query_canon()

                    assert "novel" in result
                    assert result["novel"]["title"] == "玉米棒爱吃牛角包"
                    assert "characters" in result
                    assert len(result["characters"]) == 1


class TestRAGServiceSemanticSearch:
    """测试语义检索通道"""

    @pytest.mark.asyncio
    async def test_semantic_search(self, temp_chroma_dir, mock_db_session):
        """测试多集合语义检索"""
        from app.services.rag_service import RAGService

        rag = RAGService(mock_db_session, "test_novel_1")

        # 由于需要实际的向量库，这里测试空结果
        result = await rag.semantic_search(
            query="美食",
            collections=["chapter_summaries"],
            n_results_per_collection=3
        )

        assert "chapter_summaries" in result
        # 新建向量库应该返回空结果
        assert isinstance(result["chapter_summaries"], list)

    @pytest.mark.asyncio
    async def test_semantic_search_with_rerank(self, temp_chroma_dir, mock_db_session):
        """测试语义检索 + Rerank"""
        from app.services.rag_service import RAGService

        rag = RAGService(mock_db_session, "test_novel_1")

        result = await rag.semantic_search_with_rerank(
            query="美食",
            collection="chapter_summaries",
            n_results=5,
            final_count=3
        )

        assert isinstance(result, list)


class TestRAGServiceSlidingWindow:
    """测试滑动窗口通道"""

    @pytest.mark.asyncio
    async def test_get_sliding_window(self, temp_chroma_dir, mock_db_session, mock_volume, mock_chapter):
        """测试获取滑动窗口"""
        from app.services.rag_service import RAGService

        # 设置 Volume 查询
        mock_db_session.query.return_value.filter.return_value.all.return_value = [mock_volume]
        # 设置 Chapter 查询
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = [mock_chapter]

        rag = RAGService(mock_db_session, "test_novel_1")
        result = await rag.get_sliding_window(
            current_chapter_number=2,
            window_size=1
        )

        # 由于章节号映射，应该返回空（第1章 < 2-1=1 不符合条件）
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_get_previous_chapters_summary(self, temp_chroma_dir, mock_db_session, mock_volume, mock_chapter):
        """测试获取前章摘要"""
        from app.services.rag_service import RAGService

        mock_db_session.query.return_value.filter.return_value.all.return_value = [mock_volume]
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = [mock_chapter]

        rag = RAGService(mock_db_session, "test_novel_1")
        result = await rag.get_previous_chapters_summary(
            current_chapter_number=2,
            count=1
        )

        # 可能返回空字符串或包含内容的字符串
        assert isinstance(result, str)


class TestRAGServiceContextBuilder:
    """测试上下文构建"""

    @pytest.mark.asyncio
    async def test_build_context(self, temp_chroma_dir, mock_db_session, mock_novel, mock_volume, mock_character):
        """测试构建完整上下文"""
        from app.services.rag_service import RAGService

        rag = RAGService(mock_db_session, "test_novel_1")

        # Mock 各个查询方法
        with patch.object(rag, 'sql_query_canon', return_value={
            "novel": {"id": "test_novel_1", "title": "测试小说"},
            "characters": [],
            "world_settings": [],
            "open_plot_threads": []
        }):
            with patch.object(rag, 'semantic_search', return_value={
                "chapter_summaries": [],
                "techniques": [],
                "materials": []
            }):
                with patch.object(rag, 'get_sliding_window', return_value=[]):
                    with patch.object(rag, 'get_previous_chapters_summary', return_value=""):
                        result = await rag.build_context(
                            query="写第一章",
                            current_chapter_number=1,
                            token_budget=4000
                        )

                        assert "query" in result
                        assert "canon" in result
                        assert "semantic_results" in result

    @pytest.mark.asyncio
    async def test_build_prompt_context(self, temp_chroma_dir, mock_db_session):
        """测试构建 Prompt 注入上下文"""
        from app.services.rag_service import RAGService

        rag = RAGService(mock_db_session, "test_novel_1")

        with patch.object(rag, 'build_context', return_value={
            "canon": {
                "characters": [{
                    "name": "林逸",
                    "role": "主角",
                    "description": "热爱美食的年轻人"
                }],
                "world_settings": [],
                "open_plot_threads": []
            },
            "previous_chapters_summary": "",
            "semantic_results": {
                "techniques": [],
                "materials": []
            }
        }):
            result = await rag.build_prompt_context(
                query="写第一章",
                current_chapter_number=1
            )

            assert isinstance(result, str)
            # 应该包含角色信息
            assert "林逸" in result or result == ""


class TestContextBuilder:
    """测试 ContextBuilder 类"""

    @pytest.mark.asyncio
    async def test_build_for_writer(self, temp_chroma_dir, mock_db_session):
        """测试为 Writer 构建上下文"""
        from app.services.rag_service import RAGService, ContextBuilder

        rag = RAGService(mock_db_session, "test_novel_1")
        builder = ContextBuilder(rag)

        with patch.object(rag, 'sql_query_canon', return_value={
            "novel": {"id": "test_novel_1"},
            "characters": [],
            "world_settings": []
        }):
            with patch.object(rag, 'get_sliding_window', return_value=[]):
                with patch.object(rag, 'sql_query_plot_threads', return_value=[]):
                    result = await builder.build_for_writer(
                        chapter_number=1,
                        beat_sheet=[{"beat": "开篇", "content": "介绍主角"}]
                    )

                    assert "chapter_number" in result
                    assert result["chapter_number"] == 1
                    assert "beat_sheet" in result

    @pytest.mark.asyncio
    async def test_build_for_reviewer(self, temp_chroma_dir, mock_db_session):
        """测试为 Reviewer 构建上下文"""
        from app.services.rag_service import RAGService, ContextBuilder

        rag = RAGService(mock_db_session, "test_novel_1")
        builder = ContextBuilder(rag)

        with patch.object(rag, 'sql_query_canon', return_value={
            "characters": [],
            "world_settings": []
        }):
            with patch.object(rag, 'sql_query_plot_threads', return_value=[]):
                result = await builder.build_for_reviewer(
                    chapter_number=1,
                    chapter_content="这是第一章的内容..."
                )

                assert "chapter_number" in result
                assert "chapter_content" in result
                assert result["chapter_content"] == "这是第一章的内容..."


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])