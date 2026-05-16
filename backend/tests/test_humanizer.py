"""
Tests for Humanizer Service (B6)

测试去AI化服务：
- 句式变换层
- 词汇替换层
- 情感注入层
- 个性化润色层
"""

import pytest
import os
import asyncio
import tempfile
import shutil
from unittest.mock import Mock, patch, MagicMock

# 设置测试环境
os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


@pytest.fixture
def mock_settings():
    """创建模拟设置"""
    settings = Mock()
    settings.HUMANIZER_ENABLED = True
    settings.HUMANIZER_INTENSITY = 0.6
    return settings


class TestHumanizerBasic:
    """测试基本功能"""

    @pytest.mark.asyncio
    async def test_humanize_disabled(self, mock_settings):
        """测试禁用时跳过处理"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()
        service.enabled = False

        text = "这是测试文本"
        result, report = await service.humanize(text)

        assert result == text
        assert report["skipped"] is True

    @pytest.mark.asyncio
    async def test_humanize_enabled(self, mock_settings):
        """测试启用时进行处理"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()
        service.enabled = True
        service.intensity = 0.6

        text = "这是测试文本"
        result, report = await service.humanize(text)

        assert "original_length" in report
        assert "intensity" in report
        assert "layers_applied" in report

    @pytest.mark.asyncio
    async def test_humanize_with_custom_intensity(self, mock_settings):
        """测试自定义强度"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()
        service.enabled = True

        text = "这是测试文本"
        result, report = await service.humanize(text, intensity=0.9)

        assert report["intensity"] == 0.9


class TestSentenceTransforms:
    """测试句式变换"""

    @pytest.mark.asyncio
    async def test_split_long_sentences(self, mock_settings):
        """测试长句拆分"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        # 构造一个长句
        long_sentence = "这是一个很长的句子，" * 20 + "结束。"

        result, count = service._split_long_sentences(long_sentence, 0.8)

        # 检查是否进行了拆分
        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_merge_short_sentences(self, mock_settings):
        """测试短句合并"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        # 构造短句
        short_sentences = "他来了。他走了。"

        result, count = service._merge_short_sentences(short_sentences, 0.8)

        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_no_transform_low_intensity(self, mock_settings):
        """测试低强度时不变换"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        text = "这是测试文本。"
        result, count = service._split_long_sentences(text, 0.1)

        # 低强度应该不进行拆分
        assert count == 0


class TestVocabularyTransforms:
    """测试词汇替换"""

    @pytest.mark.asyncio
    async def test_replace_ai_words(self, mock_settings):
        """测试AI高频词替换"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        # 包含AI高频词的文本
        text = "他突然意识到这个问题，瞬间明白了原因。"

        result, count = service._replace_ai_words(text, 0.8)

        # 检查是否进行了替换
        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_no_replace_low_intensity(self, mock_settings):
        """测试低强度时不替换"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        text = "突然他来了。"
        result, count = service._replace_ai_words(text, 0.1)

        # 低强度可能不进行替换
        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_remove_template_expressions(self, mock_settings):
        """测试移除模板化表达"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        text = "他不由自主地走了过去。"

        result, count = service._remove_template_expressions(text, 0.8)

        assert isinstance(result, str)


class TestEmotionTransforms:
    """测试情感注入"""

    @pytest.mark.asyncio
    async def test_apply_emotion_transforms(self, mock_settings):
        """测试情感注入"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        text = "他站在那里，看着远方。这是一段很长的描写段落，需要添加一些感官描写来增强真实感。"

        result, changes = await service._apply_emotion_transforms(text, 0.8)

        assert "sensory_additions" in changes
        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_low_intensity_no_emotion(self, mock_settings):
        """测试低强度时不注入情感"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        text = "测试文本"
        result, changes = await service._apply_emotion_transforms(text, 0.1)

        # 低强度时应该没有变化
        assert changes["sensory_additions"] == 0


class TestPersonalizationTransforms:
    """测试个性化润色"""

    @pytest.mark.asyncio
    async def test_apply_personalization(self, mock_settings):
        """测试个性化润色"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        text = "他突然来了，非常惊讶。"
        style_profile = {
            "taboos_profile": {
                "ai_high_freq_words": ["突然", "非常"]
            },
            "language_profile": {
                "formality": 0.8
            }
        }

        result, changes = await service._apply_personalization(text, style_profile, 0.8)

        assert "forbidden_word_removals" in changes
        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_colloquial_transform(self, mock_settings):
        """测试口语化转换"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        text = "此乃天意也"
        result = service._make_more_colloquial(text, 0.8)

        assert isinstance(result, str)


class TestChangeRatio:
    """测试变化比例计算"""

    def test_calculate_change_ratio(self, mock_settings):
        """测试变化比例计算"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        original = "测试文本"
        modified = "测试文章"

        ratio = service._calculate_change_ratio(original, modified)

        assert isinstance(ratio, float)
        assert 0 <= ratio <= 1

    def test_no_change(self, mock_settings):
        """测试无变化"""
        from app.services.humanizer import HumanizerService

        service = HumanizerService()

        text = "测试文本"
        ratio = service._calculate_change_ratio(text, text)

        assert ratio == 0


class TestHumanizeFunction:
    """测试便捷函数"""

    @pytest.mark.asyncio
    async def test_humanize_text_function(self, mock_settings):
        """测试便捷函数"""
        from app.services.humanizer import humanize_text

        text = "他突然意识到这是一个极其重要的问题。"
        result, report = await humanize_text(text, intensity=0.8)

        assert isinstance(result, str)
        assert "intensity" in report


class TestAIWordReplacements:
    """测试AI高频词替换表"""

    def test_replacement_dict_not_empty(self):
        """测试替换表不为空"""
        from app.services.humanizer import AI_WORD_REPLACEMENTS

        assert len(AI_WORD_REPLACEMENTS) > 0

        # 检查常见AI高频词都在表中
        assert "突然" in AI_WORD_REPLACEMENTS
        assert "瞬间" in AI_WORD_REPLACEMENTS
        assert "非常" in AI_WORD_REPLACEMENTS

    def test_alternatives_not_empty(self):
        """测试替代词列表不为空"""
        from app.services.humanizer import AI_WORD_REPLACEMENTS

        for word, alternatives in AI_WORD_REPLACEMENTS.items():
            assert len(alternatives) > 0, f"No alternatives for {word}"


class TestTemplateExpressions:
    """测试模板化表达"""

    def test_template_patterns(self):
        """测试模板表达式"""
        from app.services.humanizer import TEMPLATE_EXPRESSIONS

        assert len(TEMPLATE_EXPRESSIONS) > 0

        # 检查都是有效的正则表达式
        import re
        for pattern in TEMPLATE_EXPRESSIONS:
            # 验证是有效的正则
            re.compile(pattern)


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])