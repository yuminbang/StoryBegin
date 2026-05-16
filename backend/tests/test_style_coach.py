"""
Tests for Style Coach Service (B5)

测试风格教练服务：
- 风格管理
- 风格约束清单生成
- 风格强度控制
- 多风格混合
- 写前风格注入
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
def mock_style():
    """创建模拟风格对象"""
    style = Mock()
    style.id = "style_1"
    style.user_id = "user_1"
    style.novel_id = "novel_1"
    style.name = "金庸风格"
    style.author_name = "金庸"
    style.description = "武侠风格"
    style.intensity = 0.6
    style.is_preset = True
    style.sample_texts = ["测试文本"]
    style.status = "completed"
    style.narration_profile = {
        "perspective": "第三人称",
        "closeness": 0.6,
        "inner_monologue_ratio": 0.2,
        "narrator_preference": "全知视角"
    }
    style.language_profile = {
        "formality": 0.8,
        "long_short_sentence_ratio": 0.7,
        "colloquial_density": 0.2,
        "metaphor_density": 0.5
    }
    style.pacing_profile = {
        "progress_interval": 1200,
        "turn_preference": 0.5,
        "info_increment_requirement": True
    }
    style.markers_profile = {
        "catchphrases": ["且慢", "岂有此理"],
        "common_images": ["剑气纵横", "长啸一声"]
    }
    style.taboos_profile = {
        "ai_high_freq_words": ["突然", "瞬间", "猛然"],
        "template_expressions": [],
        "forbidden_structures": []
    }
    return style


class TestStyleManagement:
    """测试风格管理"""

    @pytest.mark.asyncio
    async def test_get_style(self, temp_chroma_dir, mock_db_session, mock_style):
        """测试获取风格"""
        from app.services.style_coach import StyleCoachService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_style

        mock_db_session.query.return_value = mock_query

        coach = StyleCoachService(mock_db_session, "novel_1")
        result = await coach.get_style("style_1")

        assert result is not None
        assert result.name == "金庸风格"

    @pytest.mark.asyncio
    async def test_create_style(self, temp_chroma_dir, mock_db_session):
        """测试创建风格"""
        from app.services.style_coach import StyleCoachService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        coach = StyleCoachService(mock_db_session, "novel_1")
        result = await coach.create_style(
            name="测试风格",
            user_id="user_1",
            sample_texts=["样本1", "样本2"],
            intensity=0.6
        )

        assert result.name == "测试风格"
        mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_style_intensity(self, temp_chroma_dir, mock_db_session, mock_style):
        """测试更新风格强度"""
        from app.services.style_coach import StyleCoachService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_style

        mock_db_session.query.return_value = mock_query
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        coach = StyleCoachService(mock_db_session, "novel_1")
        result = await coach.update_style_intensity("style_1", 0.9)

        assert result.intensity == 0.9

    @pytest.mark.asyncio
    async def test_intensity_clamping(self, temp_chroma_dir, mock_db_session, mock_style):
        """测试强度值限制"""
        from app.services.style_coach import StyleCoachService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_style

        mock_db_session.query.return_value = mock_query
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        coach = StyleCoachService(mock_db_session, "novel_1")

        # 测试超过上限
        result = await coach.update_style_intensity("style_1", 1.5)
        assert result.intensity == 1.0

        # 测试低于下限
        result = await coach.update_style_intensity("style_1", -0.5)
        assert result.intensity == 0.0


class TestStyleIntensity:
    """测试风格强度"""

    def test_get_label(self):
        """测试强度标签"""
        from app.services.style_coach import StyleIntensity

        assert StyleIntensity.get_label(0.2) == "subtle"
        assert StyleIntensity.get_label(0.5) == "moderate"
        assert StyleIntensity.get_label(0.8) == "strong"

    def test_constants(self):
        """测试强度常量"""
        from app.services.style_coach import StyleIntensity

        assert StyleIntensity.SUBTLE == 0.3
        assert StyleIntensity.MODERATE == 0.6
        assert StyleIntensity.STRONG == 0.9


class TestConstraintGeneration:
    """测试约束清单生成"""

    @pytest.mark.asyncio
    async def test_generate_chapter_constraints(self, temp_chroma_dir, mock_db_session, mock_style):
        """测试生成章节约束"""
        from app.services.style_coach import StyleCoachService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_style

        mock_db_session.query.return_value = mock_query

        coach = StyleCoachService(mock_db_session, "novel_1")
        result = await coach.generate_chapter_constraints(
            style_id="style_1",
            chapter_number=1
        )

        assert result is not None
        assert "style_name" in result
        assert "narration_constraints" in result
        assert "language_constraints" in result
        assert "pacing_constraints" in result
        assert "taboo_list" in result

    @pytest.mark.asyncio
    async def test_build_narration_constraints(self, temp_chroma_dir, mock_db_session):
        """测试构建叙述约束"""
        from app.services.style_coach import StyleCoachService

        coach = StyleCoachService(mock_db_session, "novel_1")

        profile = {
            "perspective": "第三人称",
            "closeness": 0.8,
            "inner_monologue_ratio": 0.3
        }

        result = coach._build_narration_constraints(profile, 0.6)

        assert "perspective" in result
        assert result["perspective"] == "第三人称"
        assert "narrative_distance" in result

    @pytest.mark.asyncio
    async def test_build_language_constraints(self, temp_chroma_dir, mock_db_session):
        """测试构建语言约束"""
        from app.services.style_coach import StyleCoachService

        coach = StyleCoachService(mock_db_session, "novel_1")

        profile = {
            "formality": 0.8,
            "long_short_sentence_ratio": 0.7,
            "forbidden_words": ["测试词"]
        }

        result = coach._build_language_constraints(profile, 0.6)

        assert "formality_level" in result
        assert "sentence_preference" in result

    @pytest.mark.asyncio
    async def test_build_taboo_list(self, temp_chroma_dir, mock_db_session):
        """测试构建禁忌清单"""
        from app.services.style_coach import StyleCoachService

        coach = StyleCoachService(mock_db_session, "novel_1")

        profile = {
            "ai_high_freq_words": ["突然", "瞬间"],
            "template_expressions": ["模板1"]
        }

        result = coach._build_taboo_list(profile, 0.6)

        assert "avoid_ai_words" in result
        assert "突然" in result["avoid_ai_words"]


class TestStyleMixing:
    """测试风格混合"""

    @pytest.mark.asyncio
    async def test_mix_styles(self, temp_chroma_dir, mock_db_session, mock_style):
        """测试混合风格"""
        from app.services.style_coach import StyleCoachService

        # 创建第二个风格
        mock_style2 = Mock()
        mock_style2.id = "style_2"
        mock_style2.name = "古龙风格"
        mock_style2.intensity = 0.7
        mock_style2.narration_profile = {
            "perspective": "第三人称",
            "closeness": 0.8
        }
        mock_style2.language_profile = {
            "formality": 0.5,
            "long_short_sentence_ratio": 0.3
        }
        mock_style2.pacing_profile = {}
        mock_style2.markers_profile = {
            "catchphrases": ["没有人"],
            "common_images": ["冷", "快"]
        }
        mock_style2.taboos_profile = {
            "ai_high_freq_words": ["突然"]
        }

        call_count = [0]

        def mock_query_side_effect(*args, **kwargs):
            call_count[0] += 1
            mock_result = Mock()
            if call_count[0] == 1:
                mock_result.filter.return_value.first.return_value = mock_style
            else:
                mock_result.filter.return_value.first.return_value = mock_style2
            return mock_result

        mock_db_session.query.side_effect = mock_query_side_effect

        coach = StyleCoachService(mock_db_session, "novel_1")
        result = await coach.mix_styles(
            style_ids=["style_1", "style_2"],
            weights=[0.6, 0.4]
        )

        assert "narration_profile" in result
        assert "language_profile" in result
        assert "mixed_intensity" in result

    @pytest.mark.asyncio
    async def test_mix_profiles(self, temp_chroma_dir, mock_db_session):
        """测试混合画像"""
        from app.services.style_coach import StyleCoachService

        coach = StyleCoachService(mock_db_session, "novel_1")

        profiles = [
            {"formality": 0.8, "test": 1},
            {"formality": 0.4, "test": 2}
        ]
        weights = [0.6, 0.4]

        result = coach._mix_profiles(profiles, weights)

        # 加权平均: 0.8 * 0.6 + 0.4 * 0.4 = 0.64
        assert abs(result["formality"] - 0.64) < 0.01


class TestStylePromptInjection:
    """测试风格注入"""

    @pytest.mark.asyncio
    async def test_build_style_prompt_context(self, temp_chroma_dir, mock_db_session, mock_style):
        """测试构建风格注入 Prompt"""
        from app.services.style_coach import StyleCoachService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_style

        mock_db_session.query.return_value = mock_query

        coach = StyleCoachService(mock_db_session, "novel_1")
        result = await coach.build_style_prompt_context(
            style_id="style_1",
            chapter_number=1
        )

        assert "【风格约束" in result
        assert "金庸风格" in result


class TestPresetStyle:
    """测试预置风格"""

    def test_all_presets(self):
        """测试获取所有预置风格"""
        from app.models.author_style import PresetStyle

        presets = PresetStyle.all()

        assert len(presets) == 6
        assert "金庸" in presets
        assert "古龙" in presets

    def test_get_default_profile(self):
        """测试获取预置风格默认画像"""
        from app.models.author_style import PresetStyle

        profile = PresetStyle.get_default_profile("金庸")

        assert "narration_profile" in profile
        assert "language_profile" in profile
        assert profile["narration_profile"]["perspective"] == "第三人称"

    def test_get_unknown_profile(self):
        """测试获取未知风格的默认画像"""
        from app.models.author_style import PresetStyle

        profile = PresetStyle.get_default_profile("未知风格")

        assert profile == {}


class TestStyleAnalysis:
    """测试风格分析"""

    @pytest.mark.asyncio
    async def test_analyze_sample_texts(self, temp_chroma_dir, mock_db_session):
        """测试分析样本文本"""
        from app.services.style_coach import StyleCoachService

        coach = StyleCoachService(mock_db_session, "novel_1")

        result = await coach.analyze_sample_texts([
            "这是第一段测试文本。",
            "这是第二段测试文本。"
        ])

        assert "sample_count" in result
        assert result["sample_count"] == 2
        assert "narration_profile" in result


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])