"""
Tests for Researcher Service (C2)

测试 Researcher Agent 联网搜索：
- 搜索功能
- 知识盲区检测
- 关键词提取
- 内容摘要与改写
- 知识入库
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
def mock_settings():
    """创建模拟设置"""
    settings = Mock()
    settings.SEARCH_PROVIDER = "tavily"
    settings.TAVILY_API_KEY = "test_key"
    return settings


@pytest.fixture
def mock_search_result():
    """创建模拟搜索结果"""
    result = Mock()
    result.title = "测试文章"
    result.url = "https://example.com/test"
    result.content = "这是一篇测试文章的内容，包含了一些有用的信息。"
    result.score = 0.9
    return result


class TestSearchFunction:
    """测试搜索功能"""

    @pytest.mark.asyncio
    async def test_search_with_cache(self, mock_settings, mock_search_result):
        """测试搜索缓存功能"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()
        service.settings = mock_settings
        service._daily_limit = 100

        # Mock 搜索 API
        with patch.object(service, '_call_search_api', return_value=[mock_search_result]):
            # 第一次搜索
            result1 = await service.search("测试关键词")

            assert len(result1) == 1

            # 第二次搜索应该使用缓存
            result2 = await service.search("测试关键词")
            assert len(result2) == 1

    @pytest.mark.asyncio
    async def test_search_daily_limit(self, mock_settings):
        """测试每日搜索限制"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()
        service.settings = mock_settings
        service._daily_limit = 0  # 设置为 0 测试限制

        result = await service.search("测试")

        assert result == []

    @pytest.mark.asyncio
    async def test_search_result_to_dict(self, mock_search_result):
        """测试搜索结果转换"""
        from app.services.researcher_service import SearchResult

        result = SearchResult(
            title="测试",
            url="https://example.com",
            content="内容",
            score=0.8
        )

        d = result.to_dict()

        assert d["title"] == "测试"
        assert d["url"] == "https://example.com"
        assert d["score"] == 0.8


class TestKnowledgeGapDetection:
    """测试知识盲区检测"""

    @pytest.mark.asyncio
    async def test_detect_fact_gaps(self):
        """测试事实型知识盲区检测"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()

        content = "这个故事涉及到法律和医学方面的专业知识。"
        gaps = service._detect_fact_gaps(content)

        assert len(gaps) >= 2
        gap_types = [g.gap_type for g in gaps]
        assert all(gt == "fact" for gt in gap_types)

    @pytest.mark.asyncio
    async def test_detect_technique_gaps(self):
        """测试技巧型知识盲区检测"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()

        content = "这段描写的节奏不够好，悬念也不够强。"
        gaps = service._detect_technique_gaps(content)

        assert len(gaps) >= 1

    @pytest.mark.asyncio
    async def test_detect_setting_gaps(self):
        """测试设定型知识盲区检测"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()

        content = "这个世界观设定不清楚，时代背景也不清楚。"
        gaps = service._detect_setting_gaps(content)

        assert len(gaps) >= 1

    @pytest.mark.asyncio
    async def test_detect_knowledge_gaps(self):
        """测试综合知识盲区检测"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()

        content = "这个故事涉及到法律知识，但是节奏不够好。"
        gaps = await service.detect_knowledge_gaps("上下文", content)

        assert len(gaps) >= 1
        # 应该按优先级排序
        priorities = [g.priority for g in gaps]
        assert priorities == sorted(priorities, reverse=True)

    def test_knowledge_gap_to_dict(self):
        """测试知识盲区转换"""
        from app.services.researcher_service import KnowledgeGap

        gap = KnowledgeGap(
            gap_type="fact",
            description="测试盲区",
            keywords=["关键词1", "关键词2"],
            priority=2
        )

        d = gap.to_dict()

        assert d["gap_type"] == "fact"
        assert d["description"] == "测试盲区"
        assert len(d["keywords"]) == 2


class TestKeywordExtraction:
    """测试关键词提取"""

    @pytest.mark.asyncio
    async def test_extract_keywords(self):
        """测试关键词提取"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()

        text = "林逸是一个热爱美食的年轻人，他在面包店遇到了玉米棒。"
        keywords = await service.extract_keywords(text, max_keywords=3)

        assert len(keywords) <= 3
        assert len(keywords) >= 1
        # 关键词应该是中文字符
        for kw in keywords:
            assert len(kw) >= 2

    @pytest.mark.asyncio
    async def test_extract_keywords_empty(self):
        """测试空文本关键词提取"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()

        keywords = await service.extract_keywords("", max_keywords=5)

        assert keywords == []


class TestContentProcessing:
    """测试内容处理"""

    @pytest.mark.asyncio
    async def test_summarize_content_short(self):
        """测试短内容摘要"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()

        content = "短内容"
        result = await service.summarize_content(content, max_length=100)

        assert result == content

    @pytest.mark.asyncio
    async def test_summarize_content_long(self):
        """测试长内容摘要"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()

        content = "这是一个很长的内容。" * 100
        result = await service.summarize_content(content, max_length=50)

        assert len(result) <= 53  # max_length + "..."
        assert result.endswith("...")


class TestTriggerMechanism:
    """测试触发机制"""

    @pytest.mark.asyncio
    async def test_check_and_research_knowledge_gap(self, mock_settings, mock_search_result):
        """测试知识盲区触发研究"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()
        service.settings = mock_settings

        mock_db = Mock()
        mock_user_id = "user_1"

        with patch.object(service, 'detect_knowledge_gaps', return_value=[
            Mock(gap_type="fact", keywords=["法律"], priority=2)
        ]):
            with patch.object(service, 'search', return_value=[mock_search_result]):
                result = await service.check_and_research(
                    trigger_type="knowledge_gap",
                    context="涉及法律知识",
                    novel_id="novel_1",
                    db=mock_db,
                    user_id=mock_user_id
                )

                assert result["triggered"] is True
                assert len(result["search_results"]) >= 1

    @pytest.mark.asyncio
    async def test_check_and_research_user_request(self, mock_settings, mock_search_result):
        """测试用户请求触发研究"""
        from app.services.researcher_service import ResearcherService

        service = ResearcherService()
        service.settings = mock_settings

        mock_db = Mock()
        mock_user_id = "user_1"

        with patch.object(service, 'search', return_value=[mock_search_result]):
            result = await service.check_and_research(
                trigger_type="user_request",
                context="请帮我搜索写作技巧",
                novel_id="novel_1",
                db=mock_db,
                user_id=mock_user_id
            )

            assert result["triggered"] is True


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])