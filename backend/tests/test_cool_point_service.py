"""
Tests for Cool Point Service (C3)

测试爽点节奏体系：
- 爽点模板管理
- 书级爽点规划
- 卷级爽点规划
- 章级爽点规划
- 场景级爽点标注
- Reviewer 节奏校验闸门
"""

import pytest
import os
import asyncio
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
def mock_novel_plan():
    """创建模拟书级爽点规划"""
    plan = Mock()
    plan.id = "novel_plan_1"
    plan.novel_id = "novel_1"
    plan.rhythm_mode = "升级流"
    plan.cool_point_density = 0.3
    plan.overall_plan = {
        "main_cool_points": [
            {"chapter_range": "5", "type": "升级", "intensity": 6},
            {"chapter_range": "10", "type": "打脸", "intensity": 7}
        ],
        "total_cool_points": 2,
        "avg_interval": 5
    }
    plan.climax_chapters = [
        {"chapter": 25, "intensity": 9, "description": "中期高潮"},
        {"chapter": 50, "intensity": 10, "description": "最终高潮"}
    ]
    return plan


@pytest.fixture
def mock_volume_plan():
    """创建模拟卷级爽点规划"""
    plan = Mock()
    plan.id = "volume_plan_1"
    plan.novel_id = "novel_1"
    plan.volume_number = 1
    plan.volume_climax = {
        "chapter": 25,
        "type": "打脸",
        "intensity": 9,
        "description": "主角身份揭露"
    }
    plan.chapter_distribution = [
        {"chapter": 5, "type": "小爽", "intensity": 4},
        {"chapter": 15, "type": "中爽", "intensity": 6}
    ]
    return plan


@pytest.fixture
def mock_chapter_plan():
    """创建模拟章级爽点规划"""
    plan = Mock()
    plan.id = "chapter_plan_1"
    plan.novel_id = "novel_1"
    plan.chapter_number = 1
    plan.curve_pattern = "压抬爆收"
    plan.cool_points = [
        {"beat_number": 3, "type": "打脸", "intensity": 8}
    ]
    plan.emotion_curve = [
        {"beat": 1, "mood": "压抑"},
        {"beat": 2, "mood": "期待"},
        {"beat": 3, "mood": "爆发"},
        {"beat": 4, "mood": "释放"},
        {"beat": 5, "mood": "余韵"}
    ]
    plan.total_score = 8.0
    plan.rhythm_check = True
    return plan


@pytest.fixture
def mock_scene_cool_point():
    """创建模拟场景爽点"""
    point = Mock()
    point.id = "scene_point_1"
    point.novel_id = "novel_1"
    point.chapter_number = 1
    point.beat_number = 3
    point.point_type = "打脸"
    point.intensity = 8
    point.description = "主角实力揭露，全场震惊"
    point.key_elements = ["期待值管理", "压抑程度", "爆发力度"]
    point.involved_characters = ["林逸", "反派A"]
    point.effectiveness_evaluation = {"score": 8, "feedback": "情绪释放到位"}
    return point


@pytest.fixture
def mock_template():
    """创建模拟爽点模板"""
    template = Mock()
    template.id = "template_1"
    template.user_id = "user_1"
    template.point_type = "打脸"
    template.name = "身份揭露打脸"
    template.description = "主角隐藏身份被揭露"
    template.structure = ["铺垫压抑", "触发点", "身份揭露", "全场震惊", "爽感释放"]
    template.key_elements = ["压抑程度", "反差程度", "震惊程度"]
    template.example = "当主角说出自己就是那位神秘大佬时..."
    template.applicable_scenarios = ["身份类", "隐藏实力类"]
    template.effectiveness_score = 8
    template.usage_count = 10
    return template


class TestCoolPointTemplate:
    """测试爽点模板管理"""

    @pytest.mark.asyncio
    async def test_get_templates(self, mock_db_session, mock_template):
        """测试获取爽点模板"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [mock_template]

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.get_templates()

        assert len(result) == 1
        assert result[0].name == "身份揭露打脸"

    @pytest.mark.asyncio
    async def test_get_templates_by_type(self, mock_db_session, mock_template):
        """测试按类型获取爽点模板"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [mock_template]

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.get_templates(point_type="打脸")

        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_create_template(self, mock_db_session):
        """测试创建爽点模板"""
        from app.services.cool_point_service import CoolPointService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.create_template(
            point_type="打脸",
            name="测试模板",
            description="测试描述",
            user_id="user_1"
        )

        assert result is not None
        mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_init_default_templates(self, mock_db_session):
        """测试初始化默认模板"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = None  # 模板不存在

        mock_db_session.query.return_value = mock_query
        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = CoolPointService(mock_db_session, "novel_1")
        await service.init_default_templates("user_1")

        # 应该添加多个默认模板
        assert mock_db_session.add.call_count >= 1


class TestNovelCoolPointPlan:
    """测试书级爽点规划"""

    @pytest.mark.asyncio
    async def test_get_novel_plan(self, mock_db_session, mock_novel_plan):
        """测试获取书级爽点规划"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_novel_plan

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.get_novel_plan()

        assert result is not None
        assert result.rhythm_mode == "升级流"

    @pytest.mark.asyncio
    async def test_create_novel_plan(self, mock_db_session):
        """测试创建书级爽点规划"""
        from app.services.cool_point_service import CoolPointService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.create_novel_plan(
            rhythm_mode="升级流",
            cool_point_density=0.3
        )

        assert result is not None
        mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_novel_plan(self, mock_db_session):
        """测试生成书级爽点规划"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = None  # 不存在规划

        mock_db_session.query.return_value = mock_query
        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.generate_novel_plan(
            total_chapters=100,
            rhythm_mode="升级流"
        )

        assert result is not None
        # 检查总体规划
        assert result.overall_plan is not None
        assert "main_cool_points" in result.overall_plan

    @pytest.mark.asyncio
    async def test_generate_novel_plan_update_existing(self, mock_db_session, mock_novel_plan):
        """测试更新已存在的书级爽点规划"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_novel_plan

        mock_db_session.query.return_value = mock_query
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.generate_novel_plan(
            total_chapters=50,
            rhythm_mode="复仇流"
        )

        assert result is not None
        mock_db_session.commit.assert_called()


class TestVolumeCoolPointPlan:
    """测试卷级爽点规划"""

    @pytest.mark.asyncio
    async def test_get_volume_plan(self, mock_db_session, mock_volume_plan):
        """测试获取卷级爽点规划"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_volume_plan

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.get_volume_plan(1)

        assert result is not None
        assert result.volume_number == 1

    @pytest.mark.asyncio
    async def test_create_volume_plan(self, mock_db_session):
        """测试创建卷级爽点规划"""
        from app.services.cool_point_service import CoolPointService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.create_volume_plan(
            volume_number=1,
            volume_climax={"chapter": 25, "type": "打脸", "intensity": 9}
        )

        assert result is not None
        mock_db_session.add.assert_called_once()


class TestChapterCoolPointPlan:
    """测试章级爽点规划"""

    @pytest.mark.asyncio
    async def test_get_chapter_plan(self, mock_db_session, mock_chapter_plan):
        """测试获取章级爽点规划"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_chapter_plan

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.get_chapter_plan(1)

        assert result is not None
        assert result.chapter_number == 1

    @pytest.mark.asyncio
    async def test_create_chapter_plan(self, mock_db_session):
        """测试创建章级爽点规划"""
        from app.services.cool_point_service import CoolPointService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.create_chapter_plan(
            chapter_number=1,
            curve_pattern="压抬爆收"
        )

        assert result is not None
        mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_chapter_curve(self, mock_db_session):
        """测试生成章节爽点曲线"""
        from app.services.cool_point_service import CoolPointService

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.generate_chapter_curve(
            chapter_number=1,
            beat_count=5
        )

        assert result is not None
        assert "curve_pattern" in result
        assert "emotion_curve" in result
        assert len(result["emotion_curve"]) == 5

    @pytest.mark.asyncio
    async def test_generate_chapter_curve_short(self, mock_db_session):
        """测试短章节爽点曲线"""
        from app.services.cool_point_service import CoolPointService

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.generate_chapter_curve(
            chapter_number=1,
            beat_count=3
        )

        assert result["curve_pattern"] == "压爆"
        assert len(result["emotion_curve"]) == 3


class TestSceneCoolPoint:
    """测试场景级爽点标注"""

    @pytest.mark.asyncio
    async def test_create_scene_cool_point(self, mock_db_session):
        """测试创建场景爽点"""
        from app.services.cool_point_service import CoolPointService

        mock_db_session.add = Mock()
        mock_db_session.commit = Mock()
        mock_db_session.refresh = Mock()

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.create_scene_cool_point(
            chapter_number=1,
            beat_number=3,
            point_type="打脸",
            intensity=8,
            description="主角实力揭露"
        )

        assert result is not None
        mock_db_session.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_scene_cool_points(self, mock_db_session, mock_scene_cool_point):
        """测试获取章节场景爽点"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.all.return_value = [mock_scene_cool_point]

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.get_scene_cool_points(1)

        assert len(result) == 1
        assert result[0].point_type == "打脸"


class TestChapterRhythmValidation:
    """测试章节节奏校验"""

    @pytest.mark.asyncio
    async def test_validate_chapter_rhythm_good(self, mock_db_session, mock_chapter_plan):
        """测试节奏良好的章节"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_chapter_plan

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")

        beats = [
            {"beat_number": 1, "mood": "压抑", "content": "铺垫"},
            {"beat_number": 2, "mood": "期待", "content": "期待"},
            {"beat_number": 3, "mood": "爆发", "content": "打脸爽点"},
            {"beat_number": 4, "mood": "释放", "content": "释放"},
            {"beat_number": 5, "mood": "余韵", "content": "收尾"}
        ]

        result = await service.validate_chapter_rhythm(1, beats)

        assert result["valid"] is True
        assert result["score"] >= 5

    @pytest.mark.asyncio
    async def test_validate_chapter_rhythm_no_cool_point(self, mock_db_session, mock_chapter_plan):
        """测试缺少爽点的章节"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_chapter_plan

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")

        beats = [
            {"beat_number": 1, "mood": "平静", "content": "日常"},
            {"beat_number": 2, "mood": "平静", "content": "日常"},
            {"beat_number": 3, "mood": "平静", "content": "日常"}
        ]

        result = await service.validate_chapter_rhythm(1, beats)

        assert result["valid"] is False
        assert any("缺少爽点" in issue for issue in result["issues"])

    @pytest.mark.asyncio
    async def test_validate_chapter_rhythm_no_mood_change(self, mock_db_session, mock_chapter_plan):
        """测试情绪变化不足的章节"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_chapter_plan

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")

        beats = [
            {"beat_number": 1, "mood": "平静", "content": "日常打脸"},
            {"beat_number": 2, "mood": "平静", "content": "继续打脸"},
            {"beat_number": 3, "mood": "平静", "content": "打脸"}
        ]

        result = await service.validate_chapter_rhythm(1, beats)

        assert result["valid"] is False
        assert any("情绪变化不足" in issue for issue in result["issues"])


class TestCoolPointStatistics:
    """测试爽点统计"""

    @pytest.mark.asyncio
    async def test_get_cool_point_stats(self, mock_db_session, mock_scene_cool_point):
        """测试获取爽点统计"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [mock_scene_cool_point]

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.get_cool_point_stats()

        assert result["total_scene_points"] == 1
        assert "打脸" in result["by_type"]
        assert result["avg_intensity"] == 8

    @pytest.mark.asyncio
    async def test_get_cool_point_stats_empty(self, mock_db_session):
        """测试空爽点统计"""
        from app.services.cool_point_service import CoolPointService

        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = []

        mock_db_session.query.return_value = mock_query

        service = CoolPointService(mock_db_session, "novel_1")
        result = await service.get_cool_point_stats()

        assert result["total_scene_points"] == 0
        assert result["avg_intensity"] == 0


class TestEffectiveTechniqueSaving:
    """测试有效爽点写法沉淀"""

    @pytest.mark.asyncio
    async def test_save_effective_technique(self, mock_db_session, mock_scene_cool_point):
        """测试保存有效爽点写法"""
        from app.services.cool_point_service import CoolPointService

        mock_db_session.commit = Mock()

        service = CoolPointService(mock_db_session, "novel_1")
        await service.save_effective_technique(
            chapter_number=1,
            cool_point=mock_scene_cool_point,
            effectiveness_score=8,
            feedback="情绪释放到位"
        )

        mock_db_session.commit.assert_called_once()
        assert mock_scene_cool_point.effectiveness_evaluation is not None


class TestCoolPointTypes:
    """测试爽点类型枚举"""

    def test_all_cool_point_types(self):
        """测试获取所有爽点类型"""
        from app.models.cool_point import CoolPointType

        types = CoolPointType.all()

        assert len(types) == 10
        assert CoolPointType.SLAP_FACE in types
        assert CoolPointType.COUNTERATTACK in types
        assert CoolPointType.SHOW_OFF in types

    def test_intensity_from_score(self):
        """测试强度等级转换"""
        from app.models.cool_point import CoolPointIntensity

        assert CoolPointIntensity.from_score(2) == CoolPointIntensity.MILD
        assert CoolPointIntensity.from_score(5) == CoolPointIntensity.MODERATE
        assert CoolPointIntensity.from_score(7) == CoolPointIntensity.STRONG
        assert CoolPointIntensity.from_score(9) == CoolPointIntensity.EXPLOSIVE

    def test_all_rhythm_modes(self):
        """测试获取所有节奏模式"""
        from app.models.cool_point import CoolPointRhythm

        modes = CoolPointRhythm.all()

        assert len(modes) == 6
        assert CoolPointRhythm.UPGRADE_FLOW in modes
        assert CoolPointRhythm.REVENGE_FLOW in modes


class TestTypeForMode:
    """测试根据节奏模式获取爽点类型"""

    def test_get_type_for_upgrade_flow(self, mock_db_session):
        """测试升级流爽点类型"""
        from app.services.cool_point_service import CoolPointService

        service = CoolPointService(mock_db_session, "novel_1")

        type1 = service._get_type_for_mode("升级流", 0)
        type2 = service._get_type_for_mode("升级流", 1)

        assert type1 == "升级"
        assert type2 == "打脸"

    def test_get_type_for_revenge_flow(self, mock_db_session):
        """测试复仇流爽点类型"""
        from app.services.cool_point_service import CoolPointService

        service = CoolPointService(mock_db_session, "novel_1")

        type1 = service._get_type_for_mode("复仇流", 0)
        type2 = service._get_type_for_mode("复仇流", 1)

        assert type1 == "复仇"
        assert type2 == "打脸"


class TestIsCoolBeat:
    """测试爽点 Beat 判断"""

    def test_is_cool_beat_positive(self, mock_db_session):
        """测试是爽点 Beat"""
        from app.services.cool_point_service import CoolPointService

        service = CoolPointService(mock_db_session, "novel_1")

        assert service._is_cool_beat({"mood": "爆发", "content": ""}) is True
        assert service._is_cool_beat({"mood": "", "content": "打脸现场"}) is True
        assert service._is_cool_beat({"mood": "释放", "content": ""}) is True

    def test_is_cool_beat_negative(self, mock_db_session):
        """测试不是爽点 Beat"""
        from app.services.cool_point_service import CoolPointService

        service = CoolPointService(mock_db_session, "novel_1")

        assert service._is_cool_beat({"mood": "平静", "content": "日常"}) is False
        assert service._is_cool_beat({"mood": "期待", "content": "铺垫"}) is False


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])