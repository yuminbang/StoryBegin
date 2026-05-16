"""
Tests for Outline Service (C1)

测试三级大纲体系：
- L1 总大纲生成
- L2 分卷大纲生成
- L3 章节细纲生成
- 大纲 QA 审查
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


@pytest.fixture
def mock_db_session():
    """创建模拟数据库会话"""
    session = Mock()
    return session


@pytest.fixture
def mock_master_outline():
    """创建模拟总大纲"""
    outline = Mock()
    outline.id = "master_1"
    outline.novel_id = "novel_1"
    outline.core_synopsis = "一个关于美食与爱情的故事"
    outline.protagonist_arc = {
        "start_state": "孤独的美食家",
        "midpoint_change": "遇到真爱",
        "end_state": "幸福的创业者"
    }
    outline.ending_direction = "大团圆结局"
    outline.volume_count = 2
    outline.total_word_count = 60000
    outline.main_conflicts = [
        {"name": "事业与爱情的抉择", "description": "主角面临创业与恋爱的冲突"}
    ]
    outline.qa_result = {
        "review_notes": ["旧备注"],
        "master_outline_document": {"basic_info": {"title": "旧文档"}}
    }
    outline.status = "approved"
    return outline


@pytest.fixture
def mock_volume_outline():
    """创建模拟分卷大纲"""
    outline = Mock()
    outline.id = "volume_outline_1"
    outline.novel_id = "novel_1"
    outline.volume_number = 1
    outline.title = "第一卷：相遇"
    outline.theme = "命运的红线"
    outline.chapter_plans = [
        {"chapter_number": 1, "title": "第一章", "core_event": "主角出场", "word_count": 3000}
    ]
    outline.volume_climax = "两人在面包店相遇"
    outline.word_budget = 30000
    outline.conflict_progress = {
        "pace": "steady",
        "volume_outline_document": {"volume_title": "旧卷文档"}
    }
    outline.status = "approved"
    return outline


@pytest.fixture
def mock_chapter_outline():
    """创建模拟章节细纲"""
    outline = Mock()
    outline.id = "chapter_outline_1"
    outline.novel_id = "novel_1"
    outline.chapter_number = 1
    outline.title = "第一章"
    outline.summary = "林逸在出租屋里醒来，开始新的一天"
    outline.beats = [
        {
            "beat_number": 1,
            "type": "Action",
            "content": "林逸醒来，看向窗外",
            "mood": "平静",
            "tone": "轻松",
            "word_budget": 800
        }
    ]
    outline.word_budget = 3000
    outline.chapter_goals = ["介绍主角", "建立场景"]
    outline.foreshadow_actions = {"plant": ["暗示即将发生的变故"]}
    outline.involved_characters = ["林逸"]
    outline.scenes = [{"location": "出租屋", "time": "清晨"}]
    outline.status = "approved"
    outline.writability_score = 8
    return outline


class TestMasterOutline:
    """测试 L1 总大纲"""

    @pytest.mark.asyncio
    async def test_get_master_outline(self, mock_db_session, mock_master_outline):
        """测试获取总大纲"""
        from app.services.outline_service import OutlineService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_master_outline

        mock_db_session.query.return_value = mock_query

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.get_master_outline()

        assert result is not None
        assert result.core_synopsis == "一个关于美食与爱情的故事"

    @pytest.mark.asyncio
    async def test_create_master_outline(self, mock_db_session):
        """测试创建总大纲"""
        from app.services.outline_service import OutlineService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.create_master_outline(
            core_synopsis="测试故事",
            volume_count=3,
            total_word_count=90000
        )

        assert result is not None
        mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_master_outline_preserves_document_merge(self, mock_db_session, mock_master_outline):
        """测试更新总大纲时文档不会被旧 qa_result 覆盖"""
        from app.services.outline_service import OutlineService

        service = OutlineService(mock_db_session, "novel_1")
        service.get_master_outline = AsyncMock(return_value=mock_master_outline)
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        result = await service.update_master_outline(
            qa_result={"manual_flag": True},
            master_outline_document={"basic_info": {"title": "新文档"}}
        )

        assert result is mock_master_outline
        assert mock_master_outline.qa_result["manual_flag"] is True
        assert mock_master_outline.qa_result["review_notes"] == ["旧备注"]
        assert mock_master_outline.qa_result["master_outline_document"]["basic_info"]["title"] == "新文档"
        mock_db_session.commit.assert_called_once()


class TestVolumeOutline:
    """测试 L2 分卷大纲"""

    @pytest.mark.asyncio
    async def test_get_volume_outlines(self, mock_db_session, mock_volume_outline):
        """测试获取分卷大纲列表"""
        from app.services.outline_service import OutlineService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.all.return_value = [mock_volume_outline]

        mock_db_session.query.return_value = mock_query

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.get_volume_outlines()

        assert len(result) == 1
        assert result[0].title == "第一卷：相遇"

    @pytest.mark.asyncio
    async def test_create_volume_outline(self, mock_db_session):
        """测试创建分卷大纲"""
        from app.services.outline_service import OutlineService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.create_volume_outline(
            volume_number=1,
            title="第一卷",
            theme="相遇",
            word_budget=30000
        )

        assert result is not None
        mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_volume_outline(self, mock_db_session, mock_volume_outline):
        """测试获取指定卷的大纲"""
        from app.services.outline_service import OutlineService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_volume_outline

        mock_db_session.query.return_value = mock_query

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.get_volume_outline(1)

        assert result is not None
        assert result.volume_number == 1

    @pytest.mark.asyncio
    async def test_update_volume_outline_preserves_document_merge(self, mock_db_session, mock_volume_outline):
        """测试更新分卷大纲时文档不会被旧 conflict_progress 覆盖"""
        from app.services.outline_service import OutlineService

        service = OutlineService(mock_db_session, "novel_1")
        service.get_volume_outline = AsyncMock(return_value=mock_volume_outline)
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        result = await service.update_volume_outline(
            1,
            conflict_progress={"manual_flag": True},
            volume_outline_document={"volume_title": "新卷文档"}
        )

        assert result is mock_volume_outline
        assert mock_volume_outline.conflict_progress["manual_flag"] is True
        assert mock_volume_outline.conflict_progress["pace"] == "steady"
        assert mock_volume_outline.conflict_progress["volume_outline_document"]["volume_title"] == "新卷文档"
        mock_db_session.commit.assert_called_once()


class TestChapterOutline:
    """测试 L3 章节细纲"""

    @pytest.mark.asyncio
    async def test_get_chapter_outlines(self, mock_db_session, mock_chapter_outline):
        """测试获取章节细纲列表"""
        from app.services.outline_service import OutlineService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.all.return_value = [mock_chapter_outline]

        mock_db_session.query.return_value = mock_query

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.get_chapter_outlines()

        assert len(result) == 1
        assert result[0].chapter_number == 1

    @pytest.mark.asyncio
    async def test_create_chapter_outline(self, mock_db_session):
        """测试创建章节细纲"""
        from app.services.outline_service import OutlineService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.create_chapter_outline(
            chapter_number=1,
            title="第一章",
            summary="测试章节",
            word_budget=3000
        )

        assert result is not None
        mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_chapter_outline(self, mock_db_session, mock_chapter_outline):
        """测试获取指定章节的细纲"""
        from app.services.outline_service import OutlineService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_chapter_outline

        mock_db_session.query.return_value = mock_query

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.get_chapter_outline(1)

        assert result is not None
        assert result.chapter_number == 1


class TestOutlineQA:
    """测试大纲 QA 审查"""

    @pytest.mark.asyncio
    async def test_review_chapter_outline(self, mock_db_session, mock_chapter_outline):
        """测试审查章节细纲"""
        from app.services.outline_service import OutlineService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_chapter_outline

        mock_db_session.query.return_value = mock_query
        mock_db_session.commit = Mock()

        service = OutlineService(mock_db_session, "novel_1")

        with patch('app.services.outline_service.llm_service') as mock_llm:
            mock_llm.generate_response = AsyncMock(return_value='{"writability_score": 8, "issues": [], "suggestions": ["增加更多细节"]}')

            result = await service.review_chapter_outline(1, mock_db_session, "user_1")

            assert result is not None


class TestWritingContext:
    """测试写作上下文准备"""

    @pytest.mark.asyncio
    async def test_prepare_writing_context(self, mock_db_session, mock_chapter_outline, mock_master_outline):
        """测试准备写作上下文"""
        from app.services.outline_service import OutlineService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_chapter_outline

        mock_db_session.query.return_value = mock_query

        service = OutlineService(mock_db_session, "novel_1")

        with patch.object(service, 'get_master_outline', return_value=mock_master_outline):
            result = await service.prepare_writing_context(1)

            assert result is not None
            assert "chapter_number" in result
            assert "beats" in result
            assert result["chapter_number"] == 1


class TestBeatType:
    """测试 Beat 类型"""

    def test_all_beat_types(self):
        """测试获取所有 Beat 类型"""
        from app.models.outline import BeatType

        types = BeatType.all()

        assert len(types) == 4
        assert "Action" in types
        assert "Reaction" in types
        assert "Conflict" in types
        assert "Outcome" in types


class TestMood:
    """测试情绪基调"""

    def test_all_moods(self):
        """测试获取所有情绪基调"""
        from app.models.outline import Mood

        moods = Mood.all()

        assert len(moods) == 9
        assert "平静" in moods
        assert "紧张" in moods


class TestTone:
    """测试叙述语调"""

    def test_all_tones(self):
        """测试获取所有叙述语调"""
        from app.models.outline import Tone

        tones = Tone.all()

        assert len(tones) == 6
        assert "轻松" in tones
        assert "严肃" in tones


class TestStructureCalculation:
    """测试结构计算"""

    @pytest.mark.asyncio
    async def test_calculate_structure_short_novel(self, mock_db_session):
        """测试短篇小说结构计算（10万字以内）"""
        from app.services.outline_service import OutlineService

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.calculate_structure(80000)

        assert result["volume_count"] == 1
        assert result["words_per_chapter"] == 2500
        assert result["total_chapters"] == 32

    @pytest.mark.asyncio
    async def test_calculate_structure_medium_novel(self, mock_db_session):
        """测试中篇小说结构计算（10-30万字）"""
        from app.services.outline_service import OutlineService

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.calculate_structure(300000)

        assert result["volume_count"] == 2
        assert result["total_chapters"] == 120

    @pytest.mark.asyncio
    async def test_calculate_structure_long_novel(self, mock_db_session):
        """测试长篇小说结构计算（60万字以上）"""
        from app.services.outline_service import OutlineService

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.calculate_structure(1000000)

        assert result["volume_count"] == 5  # 3 + (1000000 - 600000) / 200000


class TestOutlineContext:
    """测试大纲上下文获取"""

    @pytest.mark.asyncio
    async def test_get_outline_context_empty(self, mock_db_session):
        """测试空大纲上下文"""
        from app.services.outline_service import OutlineService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = None  # 无总大纲
        mock_query.order_by.return_value = mock_query
        mock_query.all.return_value = []  # 无分卷大纲

        mock_db_session.query.return_value = mock_query

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.get_outline_context()

        assert result["has_master"] == False
        assert result["existing_volumes"] == 0

    @pytest.mark.asyncio
    async def test_get_outline_context_with_data(self, mock_db_session, mock_master_outline, mock_volume_outline):
        """测试有大纲数据的上下文"""
        from app.services.outline_service import OutlineService

        def mock_query_func(model):
            mock_query = Mock()
            if "MasterOutline" in str(model):
                mock_query.filter.return_value = mock_query
                mock_query.first.return_value = mock_master_outline
            else:
                mock_query.filter.return_value = mock_query
                mock_query.order_by.return_value = mock_query
                mock_query.all.return_value = [mock_volume_outline]
            return mock_query

        mock_db_session.query = mock_query_func

        service = OutlineService(mock_db_session, "novel_1")
        result = await service.get_outline_context()

        assert result["has_master"] == True
        assert result["existing_volumes"] == 1


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
