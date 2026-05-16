"""
Tests for Material Library Service (B4)

测试素材库服务：
- 素材创建与管理
- 素材向量化
- 场景语义检索
- 素材推荐
- Material Curator 沉淀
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
def mock_material():
    """创建模拟素材对象"""
    material = Mock()
    material.id = "mat_1"
    material.user_id = "user_1"
    material.novel_id = "novel_1"
    material.title = "月光如水"
    material.content = "月光如水，倾泻在古老的城市上空，为每一座建筑镀上一层银色的光芒。"
    material.category = "描写"
    material.tags = ["环境", "月光", "城市"]
    material.source = "自动沉淀"
    material.is_active = True
    material.usage_count = 1
    material.max_usage_limit = 3
    material.quality_score = 7
    material.used_in_chapters = [{"chapter_id": "ch1", "chapter_number": 1}]
    return material


class TestMaterialManagement:
    """测试素材管理"""

    @pytest.mark.asyncio
    async def test_create_material(self, temp_chroma_dir, mock_db_session):
        """测试创建素材"""
        from app.services.material_library import MaterialLibraryService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        rag = MaterialLibraryService(mock_db_session, "novel_1")

        with patch.object(rag, 'vectorize_material', return_value=True):
            material = await rag.create_material(
                content="测试素材内容",
                user_id="user_1",
                title="测试素材",
                category="描写",
                auto_vectorize=False
            )

            assert material.content == "测试素材内容"
            mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_materials(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试获取素材列表"""
        from app.services.material_library import MaterialLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [mock_material]

        mock_db_session.query.return_value = mock_query

        rag = MaterialLibraryService(mock_db_session, "novel_1")
        result = await rag.get_materials(user_id="user_1")

        assert len(result) == 1
        assert result[0].title == "月光如水"

    @pytest.mark.asyncio
    async def test_get_materials_by_category(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试按分类获取素材"""
        from app.services.material_library import MaterialLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [mock_material]

        mock_db_session.query.return_value = mock_query

        rag = MaterialLibraryService(mock_db_session, "novel_1")
        result = await rag.get_materials(category="描写")

        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_delete_material(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试删除素材"""
        from app.services.material_library import MaterialLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_material

        mock_db_session.query.return_value = mock_query
        mock_db_session.delete = Mock()
        mock_db_session.commit = Mock()

        rag = MaterialLibraryService(mock_db_session, "novel_1")

        mock_vector_store = Mock()
        mock_vector_store.delete_item = AsyncMock(return_value=None)

        with patch.object(rag, '_get_vector_store', new_callable=AsyncMock) as mock_vs:
            mock_vs.return_value = mock_vector_store
            result = await rag.delete_material("mat_1", "user_1")

            assert result is True
            mock_db_session.delete.assert_called_once()


class TestMaterialVectorization:
    """测试素材向量化"""

    @pytest.mark.asyncio
    async def test_vectorize_material(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试素材向量化入库"""
        from app.services.material_library import MaterialLibraryService

        rag = MaterialLibraryService(mock_db_session, "novel_1")

        mock_vector_store = Mock()
        mock_vector_store.add_material = AsyncMock(return_value=True)

        with patch.object(rag, '_get_vector_store', new_callable=AsyncMock) as mock_vs:
            mock_vs.return_value = mock_vector_store

            result = await rag.vectorize_material(mock_material)

            assert result is True
            mock_vector_store.add_material.assert_called_once()


class TestMaterialSearch:
    """测试素材检索"""

    @pytest.mark.asyncio
    async def test_search_materials_for_scene(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试场景素材检索"""
        from app.services.material_library import MaterialLibraryService

        rag = MaterialLibraryService(mock_db_session, "novel_1")

        mock_search_result = [{
            "id": "novel_1:mat_1",
            "document": "月光如水",
            "metadata": {"material_id": "mat_1"},
            "distance": 0.15
        }]

        mock_vector_store = Mock()
        mock_vector_store.search_materials = AsyncMock(return_value=mock_search_result)

        with patch.object(rag, '_get_vector_store', new_callable=AsyncMock) as mock_vs:
            mock_vs.return_value = mock_vector_store

            mock_query = Mock()
            mock_query.filter.return_value = mock_query
            mock_query.first.return_value = mock_material
            mock_db_session.query.return_value = mock_query

            result = await rag.search_materials_for_scene(
                scene_description="夜晚的城市",
                top_k=3
            )

            assert len(result) >= 1
            assert result[0]["title"] == "月光如水"

    @pytest.mark.asyncio
    async def test_check_usage_limit(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试使用上限检查"""
        from app.services.material_library import MaterialLibraryService

        rag = MaterialLibraryService(mock_db_session, "novel_1")

        # 使用次数未达上限
        mock_material.usage_count = 1
        mock_material.max_usage_limit = 3
        assert rag._check_usage_limit(mock_material) is True

        # 使用次数已达上限
        mock_material.usage_count = 3
        mock_material.max_usage_limit = 3
        assert rag._check_usage_limit(mock_material) is False


class TestMaterialSuggestions:
    """测试素材推荐"""

    @pytest.mark.asyncio
    async def test_get_material_suggestions(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试获取素材建议"""
        from app.services.material_library import MaterialLibraryService

        rag = MaterialLibraryService(mock_db_session, "novel_1")

        with patch.object(rag, 'search_materials_for_scene', return_value=[{
            "id": "mat_1",
            "title": "月光如水",
            "content": "测试内容",
            "score": 0.85
        }]):
            result = await rag.get_material_suggestions(
                chapter_summary="夜晚的场景",
                max_suggestions=2
            )

            assert "description_materials" in result
            assert "golden_lines" in result

    @pytest.mark.asyncio
    async def test_build_material_prompt_context(self, temp_chroma_dir, mock_db_session):
        """测试构建素材注入 Prompt"""
        from app.services.material_library import MaterialLibraryService

        rag = MaterialLibraryService(mock_db_session, "novel_1")

        with patch.object(rag, 'get_material_suggestions', return_value={
            "description_materials": [{
                "id": "mat_1",
                "content": "月光如水，照亮了古老的街道"
            }],
            "golden_lines": [{
                "id": "mat_2",
                "content": "人生如梦，岁月如歌"
            }],
            "emotion_materials": [],
            "other_materials": []
        }):
            result = await rag.build_material_prompt_context(
                chapter_summary="夜晚的场景",
                max_suggestions=2
            )

            assert "【描写素材】" in result
            assert "【金句参考】" in result


class TestMaterialUsageTracking:
    """测试素材使用追踪"""

    @pytest.mark.asyncio
    async def test_record_material_usage(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试记录素材使用"""
        from app.services.material_library import MaterialLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_material

        mock_db_session.query.return_value = mock_query
        mock_db_session.commit = Mock()

        rag = MaterialLibraryService(mock_db_session, "novel_1")
        result = await rag.record_material_usage("mat_1", "chapter_1", 1)

        assert result is True
        assert mock_material.usage_count == 2  # 原来是 1，增加 1

    @pytest.mark.asyncio
    async def test_reset_usage_counts(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试重置使用次数"""
        from app.services.material_library import MaterialLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [mock_material]

        mock_db_session.query.return_value = mock_query
        mock_db_session.commit = Mock()

        rag = MaterialLibraryService(mock_db_session, "novel_1")
        await rag.reset_usage_counts("novel_1")

        assert mock_material.usage_count == 0
        assert mock_material.used_in_chapters == []


class TestMaterialCurator:
    """测试素材沉淀"""

    @pytest.mark.asyncio
    async def test_curate_from_chapter(self, temp_chroma_dir, mock_db_session):
        """测试从章节沉淀素材"""
        from app.services.material_library import MaterialLibraryService

        rag = MaterialLibraryService(mock_db_session, "novel_1")

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        curated_items = [{
            "content": "月光如水，照亮了古老的街道",
            "category": "描写",
            "tags": ["月光", "街道"]
        }]

        with patch.object(rag, '_find_similar_material', return_value=None):
            with patch.object(rag, 'create_material') as mock_create_mat:
                mock_create_mat.return_value = Mock(
                    id="new_mat_1",
                    title="月光如水",
                    content="月光如水，照亮了古老的街道"
                )

                result = await rag.curate_from_chapter(
                    chapter_id="chapter_1",
                    chapter_number=1,
                    chapter_content="内容",
                    user_id="user_1",
                    curated_items=curated_items
                )

                mock_create_mat.assert_called_once()
                assert len(result) == 1

    @pytest.mark.asyncio
    async def test_extract_materials_heuristic(self, temp_chroma_dir, mock_db_session):
        """测试启发式提取素材"""
        from app.services.material_library import MaterialLibraryService

        rag = MaterialLibraryService(mock_db_session, "novel_1")

        content = """
        月光如水，照亮了古老的街道。

        她的心如同被什么堵住了一般，说不出话来。

        这是一场普通的对话。
        """

        items = rag._extract_materials_heuristic(content)

        # 应该提取出包含"如"的比喻句和包含"心"的情感句
        assert len(items) >= 1
        # 检查是否包含比喻或情感分类
        categories = [item.get("category") for item in items]
        assert any(cat in ["比喻", "情感"] for cat in categories)


class TestMaterialStats:
    """测试素材统计"""

    @pytest.mark.asyncio
    async def test_get_material_stats(self, temp_chroma_dir, mock_db_session, mock_material):
        """测试获取素材统计"""
        from app.services.material_library import MaterialLibraryService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [mock_material]

        mock_db_session.query.return_value = mock_query

        rag = MaterialLibraryService(mock_db_session, "novel_1")
        stats = await rag.get_material_stats()

        assert stats["total_count"] == 1
        assert stats["active_count"] == 1
        assert "描写" in stats["by_category"]
        assert stats["avg_quality"] == 7.0


class TestMaterialCategory:
    """测试素材分类"""

    def test_all_categories(self):
        """测试获取所有分类"""
        from app.models.material import MaterialCategory

        categories = MaterialCategory.all()

        assert len(categories) == 8
        assert "描写" in categories
        assert "金句" in categories
        assert "爽点" in categories


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])