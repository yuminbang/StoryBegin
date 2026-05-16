"""
Tests for Technique Library Service (B3)

测试技巧库服务：
- 技巧创建与管理
- 技巧向量化
- 场景-技巧智能匹配
- 写前技巧注入
- Technique Miner 技巧提炼
"""

import pytest
import os
import asyncio
import tempfile
import shutil
from unittest.mock import Mock, patch, MagicMock, AsyncMock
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
def mock_technique():
    """创建模拟技巧对象"""
    technique = Mock()
    technique.id = "tech_1"
    technique.user_id = "user_1"
    technique.novel_id = "novel_1"
    technique.title = "多视角叙事"
    technique.content = "通过不同角色的视角展现同一事件，增强故事层次感"
    technique.category = "叙事"
    technique.tags = ["叙事", "视角"]
    technique.applicable_scenarios = "需要增强故事深度时"
    technique.trigger_conditions = "多角色参与的关键事件"
    technique.steps = ["选择核心事件", "确定视角角色", "按时间线切换视角"]
    technique.example = "林逸视角：他看到玉米棒走进面包店..."
    technique.counter_example = "不要随意切换视角导致混乱"
    technique.pitfalls = ["视角过多导致混乱", "时间线错乱"]
    technique.source = "写作技巧手册"
    technique.is_active = True
    technique.usage_count = 5
    technique.effectiveness_score = 8
    return technique


class TestTechniqueManagement:
    """测试技巧管理"""

    @pytest.mark.asyncio
    async def test_create_technique(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试创建技巧"""
        from app.services.technique_library import TechniqueLibraryService

        # 设置模拟
        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        rag = TechniqueLibraryService(mock_db_session, "novel_1")

        # Mock vectorize_technique 方法
        with patch.object(rag, 'vectorize_technique', return_value=True):
            technique = await rag.create_technique(
                title="测试技巧",
                content="这是测试技巧内容",
                user_id="user_1",
                category="叙事",
                tags=["测试"],
                auto_vectorize=False
            )

            assert technique.title == "测试技巧"
            mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_techniques(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试获取技巧列表"""
        from app.services.technique_library import TechniqueLibraryService

        # 设置模拟查询链
        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [mock_technique]

        mock_db_session.query.return_value = mock_query

        rag = TechniqueLibraryService(mock_db_session, "novel_1")
        result = await rag.get_techniques(user_id="user_1")

        assert len(result) == 1
        assert result[0].title == "多视角叙事"

    @pytest.mark.asyncio
    async def test_get_techniques_by_category(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试按分类获取技巧"""
        from app.services.technique_library import TechniqueLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [mock_technique]

        mock_db_session.query.return_value = mock_query

        rag = TechniqueLibraryService(mock_db_session, "novel_1")
        result = await rag.get_techniques(category="叙事")

        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_delete_technique(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试删除技巧"""
        from app.services.technique_library import TechniqueLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_technique

        mock_db_session.query.return_value = mock_query
        mock_db_session.delete = Mock()
        mock_db_session.commit = Mock()

        rag = TechniqueLibraryService(mock_db_session, "novel_1")

        # Mock vector store with async delete_item
        mock_vector_store = Mock()
        mock_vector_store.delete_item = AsyncMock(return_value=None)

        with patch.object(rag, '_get_vector_store', new_callable=AsyncMock) as mock_vs:
            mock_vs.return_value = mock_vector_store
            result = await rag.delete_technique("tech_1", "user_1")

            assert result is True
            mock_db_session.delete.assert_called_once()


class TestTechniqueVectorization:
    """测试技巧向量化"""

    @pytest.mark.asyncio
    async def test_build_technique_document(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试构建向量化文档"""
        from app.services.technique_library import TechniqueLibraryService

        rag = TechniqueLibraryService(mock_db_session, "novel_1")
        doc = rag._build_technique_document(mock_technique)

        assert "技巧名称：多视角叙事" in doc
        assert "分类：叙事" in doc
        assert "适用场景：需要增强故事深度时" in doc

    @pytest.mark.asyncio
    async def test_vectorize_technique(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试技巧向量化入库"""
        from app.services.technique_library import TechniqueLibraryService

        rag = TechniqueLibraryService(mock_db_session, "novel_1")

        # 使用真实的向量存储进行测试
        mock_vector_store = Mock()
        mock_vector_store.add_technique = AsyncMock(return_value=True)

        with patch.object(rag, '_get_vector_store', new_callable=AsyncMock) as mock_vs:
            mock_vs.return_value = mock_vector_store

            result = await rag.vectorize_technique(mock_technique)

            assert result is True
            mock_vector_store.add_technique.assert_called_once()


class TestTechniqueMatching:
    """测试技巧智能匹配"""

    @pytest.mark.asyncio
    async def test_match_techniques_for_scene(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试场景技巧匹配"""
        from app.services.technique_library import TechniqueLibraryService

        rag = TechniqueLibraryService(mock_db_session, "novel_1")

        # Mock 向量检索结果
        mock_search_result = [{
            "id": "novel_1:tech_1",
            "document": "多视角叙事技巧",
            "metadata": {"technique_id": "tech_1"},
            "distance": 0.2
        }]

        mock_vector_store = Mock()
        mock_vector_store.search_techniques = AsyncMock(return_value=mock_search_result)

        with patch.object(rag, '_get_vector_store', new_callable=AsyncMock) as mock_vs:
            mock_vs.return_value = mock_vector_store

            # Mock 数据库查询
            mock_query = Mock()
            mock_query.filter.return_value = mock_query
            mock_query.first.return_value = mock_technique
            mock_db_session.query.return_value = mock_query

            result = await rag.match_techniques_for_scene(
                scene_description="林逸和玉米棒在面包店相遇",
                beat_type="Action",
                mood="紧张",
                top_k=3
            )

            assert len(result) >= 1
            assert result[0]["title"] == "多视角叙事"

    @pytest.mark.asyncio
    async def test_get_techniques_for_beat(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试为 Beat 获取技巧"""
        from app.services.technique_library import TechniqueLibraryService

        rag = TechniqueLibraryService(mock_db_session, "novel_1")

        beat = {
            "action": "林逸决定向玉米棒表白",
            "conflict": "担心被拒绝",
            "mood": "紧张期待",
            "type": "Action"
        }

        with patch.object(rag, 'match_techniques_for_scene', return_value=[{
            "id": "tech_1",
            "title": "多视角叙事",
            "category": "叙事",
            "content": "测试内容",
            "score": 0.8
        }]):
            result = await rag.get_techniques_for_beat(beat, max_techniques=2)

            assert len(result) == 1

    @pytest.mark.asyncio
    async def test_get_techniques_for_chapter(self, temp_chroma_dir, mock_db_session):
        """测试为章节获取技巧"""
        from app.services.technique_library import TechniqueLibraryService

        rag = TechniqueLibraryService(mock_db_session, "novel_1")

        with patch.object(rag, 'match_techniques_for_scene', return_value=[{
            "id": "tech_1",
            "title": "测试技巧",
            "category": "叙事",
            "content": "测试内容",
            "score": 0.8
        }]):
            result = await rag.get_techniques_for_chapter(
                chapter_summary="林逸和玉米棒在面包店相遇",
                beat_sheet=[{"action": "相遇", "mood": "期待"}],
                max_techniques=3
            )

            assert "overall_techniques" in result
            assert "scene_techniques" in result


class TestTechniquePromptInjection:
    """测试写前技巧注入"""

    @pytest.mark.asyncio
    async def test_build_technique_prompt_context(self, temp_chroma_dir, mock_db_session):
        """测试构建技巧注入 Prompt"""
        from app.services.technique_library import TechniqueLibraryService

        rag = TechniqueLibraryService(mock_db_session, "novel_1")

        with patch.object(rag, 'get_techniques_for_chapter', return_value={
            "overall_techniques": [{
                "id": "tech_1",
                "title": "多视角叙事",
                "applicable_scenarios": "增强故事深度",
                "steps": ["选择视角", "切换视角"]
            }],
            "scene_techniques": [{
                "id": "tech_2",
                "title": "悬念营造",
                "content": "通过信息差制造悬念"
            }]
        }):
            result = await rag.build_technique_prompt_context(
                chapter_summary="林逸和玉米棒相遇",
                max_techniques=3
            )

            assert "【本章推荐技巧】" in result
            assert "多视角叙事" in result


class TestTechniqueMiner:
    """测试技巧提炼"""

    @pytest.mark.asyncio
    async def test_mine_technique_from_postmortem(self, temp_chroma_dir, mock_db_session):
        """测试从复盘中提炼技巧"""
        from app.services.technique_library import TechniqueLibraryService

        rag = TechniqueLibraryService(mock_db_session, "novel_1")

        postmortem_data = {
            "techniques_mined": [{
                "name": "有效悬念",
                "content": "通过信息差制造悬念",
                "category": "悬念",
                "tags": ["悬念", "技巧"],
                "applicable_scenarios": "关键场景转折",
                "steps": ["埋下线索", "延迟揭示"],
                "was_effective": True
            }]
        }

        # Mock 数据库和方法
        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        with patch.object(rag, '_find_similar_technique', return_value=None):
            with patch.object(rag, 'create_technique') as mock_create:
                mock_create.return_value = Mock(
                    id="new_tech_1",
                    title="有效悬念"
                )

                result = await rag.mine_technique_from_postmortem(
                    chapter_id="chapter_1",
                    chapter_number=1,
                    postmortem_data=postmortem_data,
                    user_id="user_1"
                )

                mock_create.assert_called_once()

    @pytest.mark.asyncio
    async def test_find_similar_technique(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试查找相似技巧"""
        from app.services.technique_library import TechniqueLibraryService

        rag = TechniqueLibraryService(mock_db_session, "novel_1")

        # Mock 向量检索结果 - 高相似度
        mock_search_result = [{
            "id": "novel_1:tech_1",
            "document": "多视角叙事",
            "metadata": {"technique_id": "tech_1"},
            "distance": 0.1  # 高相似度
        }]

        mock_vector_store = Mock()
        mock_vector_store.search_techniques = AsyncMock(return_value=mock_search_result)

        with patch.object(rag, '_get_vector_store', new_callable=AsyncMock) as mock_vs:
            mock_vs.return_value = mock_vector_store

            # Mock 数据库查询
            mock_query = Mock()
            mock_query.filter.return_value = mock_query
            mock_query.first.return_value = mock_technique
            mock_db_session.query.return_value = mock_query

            result = await rag._find_similar_technique(
                name="视角切换",
                content="从不同视角讲述"
            )

            assert result is not None
            assert result.title == "多视角叙事"


class TestTechniqueStats:
    """测试技巧统计"""

    @pytest.mark.asyncio
    async def test_get_technique_stats(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试获取技巧统计"""
        from app.services.technique_library import TechniqueLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [mock_technique]

        mock_db_session.query.return_value = mock_query

        rag = TechniqueLibraryService(mock_db_session, "novel_1")
        stats = await rag.get_technique_stats()

        assert stats["total_count"] == 1
        assert stats["active_count"] == 1
        assert "叙事" in stats["by_category"]
        assert stats["avg_effectiveness"] == 8.0

    @pytest.mark.asyncio
    async def test_record_technique_usage(self, temp_chroma_dir, mock_db_session, mock_technique):
        """测试记录技巧使用"""
        from app.services.technique_library import TechniqueLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_technique

        mock_db_session.query.return_value = mock_query
        mock_db_session.commit = Mock()

        rag = TechniqueLibraryService(mock_db_session, "novel_1")
        result = await rag.record_technique_usage("tech_1")

        assert result is True
        assert mock_technique.usage_count == 6  # 原来是 5，增加 1


class TestTechniqueCategory:
    """测试技巧分类"""

    def test_all_categories(self):
        """测试获取所有分类"""
        from app.models.technique import TechniqueCategory

        categories = TechniqueCategory.all()

        assert len(categories) == 9
        assert "叙事" in categories
        assert "对话" in categories
        assert "描写" in categories


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])