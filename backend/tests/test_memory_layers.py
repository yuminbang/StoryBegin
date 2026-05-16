"""
Tests for Three-Layer Memory Architecture (A2)

测试三层记忆架构：
- L1 Canon: 权威静态记忆
- L2 Plot State: 动态剧情记忆
- L3 Working Memory: 工作记忆
"""

import pytest
import os
import asyncio
from datetime import datetime
from unittest.mock import MagicMock, patch

# 设置测试环境
os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


class TestMemoryModels:
    """测试记忆模型定义"""

    def test_import_memory_models(self):
        """测试导入记忆模型"""
        from app.models.memory import (
            CanonSnapshot,
            PlotThreadV2,
            PlotThreadStatus,
            CharacterState,
            ChapterPostmortem,
            TimelineEvent
        )

        assert CanonSnapshot is not None
        assert PlotThreadV2 is not None
        assert PlotThreadStatus is not None
        assert CharacterState is not None
        assert ChapterPostmortem is not None
        assert TimelineEvent is not None

    def test_plot_thread_status_enum(self):
        """测试伏笔状态枚举"""
        from app.models.memory import PlotThreadStatus

        assert PlotThreadStatus.OPEN.value == "open"
        assert PlotThreadStatus.STRENGTHEN.value == "strengthen"
        assert PlotThreadStatus.PAYOFF.value == "payoff"
        assert PlotThreadStatus.CLOSED.value == "closed"
        assert PlotThreadStatus.RETCON.value == "retcon"

    def test_canon_snapshot_model_fields(self):
        """测试 CanonSnapshot 模型字段"""
        from app.models.memory import CanonSnapshot

        # 检查模型有必要的字段
        assert hasattr(CanonSnapshot, 'novel_id')
        assert hasattr(CanonSnapshot, 'version')
        assert hasattr(CanonSnapshot, 'snapshot')
        assert hasattr(CanonSnapshot, 'diff_from_prev')

    def test_plot_thread_v2_model_fields(self):
        """测试 PlotThreadV2 模型字段"""
        from app.models.memory import PlotThreadV2

        # 检查扩展字段
        assert hasattr(PlotThreadV2, 'expected_resolution_range')
        assert hasattr(PlotThreadV2, 'related_characters')
        assert hasattr(PlotThreadV2, 'payoff_plan')
        assert hasattr(PlotThreadV2, 'status_history')

    def test_character_state_model_fields(self):
        """测试 CharacterState 模型字段"""
        from app.models.memory import CharacterState

        assert hasattr(CharacterState, 'state_type')
        assert hasattr(CharacterState, 'state_key')
        assert hasattr(CharacterState, 'state_value')
        assert hasattr(CharacterState, 'changed_reason')

    def test_chapter_postmortem_model_fields(self):
        """测试 ChapterPostmortem 模型字段"""
        from app.models.memory import ChapterPostmortem

        assert hasattr(ChapterPostmortem, 'canon_diff')
        assert hasattr(ChapterPostmortem, 'foreshadow_updates')
        assert hasattr(ChapterPostmortem, 'techniques_mined')
        assert hasattr(ChapterPostmortem, 'materials_mined')
        assert hasattr(ChapterPostmortem, 'qa_score')

    def test_timeline_event_model_fields(self):
        """测试 TimelineEvent 模型字段"""
        from app.models.memory import TimelineEvent

        assert hasattr(TimelineEvent, 'event_name')
        assert hasattr(TimelineEvent, 'event_type')
        assert hasattr(TimelineEvent, 'in_story_time')
        assert hasattr(TimelineEvent, 'participants')


class TestMemoryHub:
    """测试 MemoryHub 服务"""

    def test_import_memory_hub(self):
        """测试导入 MemoryHub"""
        from app.services.memory_hub import MemoryHub

        assert MemoryHub is not None

    def test_memory_hub_initialization(self):
        """测试 MemoryHub 初始化"""
        from app.services.memory_hub import MemoryHub

        mock_db = MagicMock()
        hub = MemoryHub(mock_db, "test-novel-id")

        assert hub.db is mock_db
        assert hub.novel_id == "test-novel-id"

    def test_memory_hub_has_required_methods(self):
        """测试 MemoryHub 具有必要的方法"""
        from app.services.memory_hub import MemoryHub

        # L1 Canon 方法
        assert hasattr(MemoryHub, 'get_canon')
        assert hasattr(MemoryHub, 'create_canon_snapshot')
        assert hasattr(MemoryHub, 'get_canon_history')

        # L2 Plot State 方法
        assert hasattr(MemoryHub, 'get_open_plot_threads')
        assert hasattr(MemoryHub, 'create_plot_thread')
        assert hasattr(MemoryHub, 'update_plot_thread_status')
        assert hasattr(MemoryHub, 'get_character_states')
        assert hasattr(MemoryHub, 'update_character_state')
        assert hasattr(MemoryHub, 'get_timeline_events')
        assert hasattr(MemoryHub, 'add_timeline_event')

        # L3 Working Memory 方法
        assert hasattr(MemoryHub, 'get_working_memory_context')
        assert hasattr(MemoryHub, 'create_postmortem')


class TestCanonizer:
    """测试 Canonizer 服务"""

    def test_import_canonizer(self):
        """测试导入 Canonizer"""
        from app.services.memory_hub import Canonizer

        assert Canonizer is not None

    def test_canonizer_has_required_methods(self):
        """测试 Canonizer 具有必要的方法"""
        from app.services.memory_hub import Canonizer

        assert hasattr(Canonizer, 'process_chapter_changes')

    @pytest.mark.asyncio
    async def test_canonizer_process_changes(self):
        """测试 Canonizer 处理变更"""
        from app.services.memory_hub import MemoryHub, Canonizer
        from unittest.mock import AsyncMock

        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        hub = MemoryHub(mock_db, "test-novel-id")
        canonizer = Canonizer(hub)

        # 测试处理空变更
        result = await canonizer.process_chapter_changes(
            chapter_id="chapter-1",
            chapter_number=1,
            changes={}
        )

        assert "canon_updates" in result
        assert "plot_thread_updates" in result
        assert "character_state_updates" in result
        assert "timeline_events" in result


class TestDiffComputation:
    """测试差异计算"""

    def test_diff_method_exists(self):
        """测试差异计算方法存在"""
        from app.services.memory_hub import MemoryHub

        assert hasattr(MemoryHub, '_compute_diff')

    def test_compute_diff_no_change(self):
        """测试无变化时的差异"""
        from app.services.memory_hub import MemoryHub

        mock_db = MagicMock()
        hub = MemoryHub(mock_db, "test-novel-id")

        old_snapshot = {"key": "value"}
        new_snapshot = {"key": "value"}

        diff = hub._compute_diff(old_snapshot, new_snapshot)
        assert diff == []

    def test_compute_diff_with_add(self):
        """测试添加新字段的差异"""
        from app.services.memory_hub import MemoryHub

        mock_db = MagicMock()
        hub = MemoryHub(mock_db, "test-novel-id")

        old_snapshot = {"key": "value"}
        new_snapshot = {"key": "value", "new_key": "new_value"}

        diff = hub._compute_diff(old_snapshot, new_snapshot)

        assert len(diff) == 1
        assert diff[0]["type"] == "add"
        assert diff[0]["path"] == "new_key"

    def test_compute_diff_with_update(self):
        """测试更新字段的差异"""
        from app.services.memory_hub import MemoryHub

        mock_db = MagicMock()
        hub = MemoryHub(mock_db, "test-novel-id")

        old_snapshot = {"key": "old_value"}
        new_snapshot = {"key": "new_value"}

        diff = hub._compute_diff(old_snapshot, new_snapshot)

        assert len(diff) == 1
        assert diff[0]["type"] == "update"


class TestMemoryLayersIntegration:
    """测试三层记忆集成"""

    def test_three_layers_defined(self):
        """测试三层记忆定义"""
        from app.services.memory_hub import MemoryHub

        # L1 Canon 方法
        canon_methods = ['get_canon', 'create_canon_snapshot', 'get_canon_history']

        # L2 Plot State 方法
        plot_methods = ['get_open_plot_threads', 'create_plot_thread', 'update_plot_thread_status',
                        'get_character_states', 'update_character_state', 'get_timeline_events',
                        'add_timeline_event']

        # L3 Working Memory 方法
        working_methods = ['get_working_memory_context', 'create_postmortem']

        # 验证所有方法存在
        for method in canon_methods + plot_methods + working_methods:
            assert hasattr(MemoryHub, method), f"Missing method: {method}"


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])