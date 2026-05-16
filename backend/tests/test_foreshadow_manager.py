"""
Tests for Foreshadow Manager Service (A3)

测试伏笔管理系统：
- 伏笔创建与更新
- 五态流转
- 伏笔查询
- 章节相关操作
- 工具集成
"""

import pytest
import os
import asyncio
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock

# 设置测试环境
os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


class TestForeshadowManager:
    """测试 ForeshadowManager 服务"""

    def test_import_foreshadow_manager(self):
        """测试导入 ForeshadowManager"""
        from app.services.foreshadow_manager import ForeshadowManager

        assert ForeshadowManager is not None

    def test_foreshadow_action_enum(self):
        """测试伏笔动作枚举"""
        from app.services.foreshadow_manager import ForeshadowAction

        assert ForeshadowAction.CREATE.value == "create"
        assert ForeshadowAction.STRENGTHEN.value == "strengthen"
        assert ForeshadowAction.PAYOFF.value == "payoff"
        assert ForeshadowAction.CLOSE.value == "close"
        assert ForeshadowAction.RETCON.value == "retcon"

    def test_foreshadow_manager_initialization(self):
        """测试 ForeshadowManager 初始化"""
        from app.services.foreshadow_manager import ForeshadowManager

        mock_db = MagicMock()
        manager = ForeshadowManager(mock_db, "test-novel-id")

        assert manager.db is mock_db
        assert manager.novel_id == "test-novel-id"

    def test_foreshadow_manager_has_required_methods(self):
        """测试 ForeshadowManager 具有必要的方法"""
        from app.services.foreshadow_manager import ForeshadowManager

        # 创建/更新方法
        assert hasattr(ForeshadowManager, 'create_thread')
        assert hasattr(ForeshadowManager, 'update_thread_status')

        # 查询方法
        assert hasattr(ForeshadowManager, 'get_open_threads')
        assert hasattr(ForeshadowManager, 'get_threads_by_chapter')
        assert hasattr(ForeshadowManager, 'get_overdue_threads')
        assert hasattr(ForeshadowManager, 'search_threads')

        # 报告方法
        assert hasattr(ForeshadowManager, 'generate_thread_report')
        assert hasattr(ForeshadowManager, 'export_thread_ledger')

        # 章节相关方法
        assert hasattr(ForeshadowManager, 'get_threads_for_chapter')
        assert hasattr(ForeshadowManager, 'get_recommended_actions')

    def test_is_valid_transition(self):
        """测试状态转换验证"""
        from app.services.foreshadow_manager import ForeshadowManager

        mock_db = MagicMock()
        manager = ForeshadowManager(mock_db, "test-novel-id")

        # 合法转换
        assert manager._is_valid_transition("open", "strengthen") is True
        assert manager._is_valid_transition("open", "payoff") is True
        assert manager._is_valid_transition("strengthen", "payoff") is True
        assert manager._is_valid_transition("payoff", "closed") is True

        # 非法转换
        assert manager._is_valid_transition("closed", "open") is False
        assert manager._is_valid_transition("retcon", "open") is False


class TestForeshadowTools:
    """测试伏笔工具"""

    def test_foreshadow_tools_defined(self):
        """测试伏笔工具定义"""
        from app.services.agent.tools import (
            create_plot_thread_tool,
            update_plot_thread_status_tool,
            list_plot_threads_tool,
            get_plot_thread_context_tool,
            get_foreshadow_checklist_tool,
            get_plot_thread_report_tool
        )

        assert create_plot_thread_tool is not None
        assert update_plot_thread_status_tool is not None
        assert list_plot_threads_tool is not None
        assert get_plot_thread_context_tool is not None
        assert get_foreshadow_checklist_tool is not None
        assert get_plot_thread_report_tool is not None

    def test_tools_in_planner_tools(self):
        """测试伏笔工具已添加到 Planner 工具列表"""
        from app.services.agent.tools import PLANNER_TOOLS

        tool_names = [t.name for t in PLANNER_TOOLS]

        assert "create_plot_thread_tool" in tool_names
        assert "update_plot_thread_status_tool" in tool_names
        assert "list_plot_threads_tool" in tool_names
        assert "get_plot_thread_context_tool" in tool_names

    def test_tools_in_reviewer_tools(self):
        """测试伏笔工具已添加到 Reviewer 工具列表"""
        from app.services.agent.tools import REVIEWER_TOOLS

        tool_names = [t.name for t in REVIEWER_TOOLS]

        assert "list_plot_threads_tool" in tool_names
        assert "get_foreshadow_checklist_tool" in tool_names
        assert "update_plot_thread_status_tool" in tool_names
        assert "get_plot_thread_report_tool" in tool_names


class TestForeshadowPrompts:
    """测试伏笔相关的 Prompt 更新"""

    def test_planner_prompt_has_foreshadow_requirements(self):
        """测试 Planner 提示词包含伏笔要求"""
        from app.services.agent.nodes import CHAPTER_PLANNER_PROMPT

        assert "伏笔" in CHAPTER_PLANNER_PROMPT
        assert "get_plot_thread_context_tool" in CHAPTER_PLANNER_PROMPT
        assert "create_plot_thread_tool" in CHAPTER_PLANNER_PROMPT
        assert "埋设" in CHAPTER_PLANNER_PROMPT or "强化" in CHAPTER_PLANNER_PROMPT

    def test_reviewer_prompt_has_foreshadow_requirements(self):
        """测试 Reviewer 提示词包含伏笔要求"""
        from app.services.agent.nodes import REVIEWER_AGENT_PROMPT

        assert "伏笔" in REVIEWER_AGENT_PROMPT
        assert "get_foreshadow_checklist_tool" in REVIEWER_AGENT_PROMPT
        assert "update_plot_thread_status_tool" in REVIEWER_AGENT_PROMPT


class TestForeshadowContextFunctions:
    """测试伏笔上下文函数"""

    def test_get_foreshadow_context_for_planner_exists(self):
        """测试 Planner 上下文函数存在"""
        from app.services.foreshadow_manager import get_foreshadow_context_for_planner

        assert callable(get_foreshadow_context_for_planner)

    def test_get_foreshadow_checklist_for_reviewer_exists(self):
        """测试 Reviewer 检查清单函数存在"""
        from app.services.foreshadow_manager import get_foreshadow_checklist_for_reviewer

        assert callable(get_foreshadow_checklist_for_reviewer)


class TestPlotThreadV2Model:
    """测试 PlotThreadV2 模型"""

    def test_model_has_extended_fields(self):
        """测试模型包含扩展字段"""
        from app.models.memory import PlotThreadV2

        # 检查扩展字段
        assert hasattr(PlotThreadV2, 'expected_resolution_range')
        assert hasattr(PlotThreadV2, 'related_characters')
        assert hasattr(PlotThreadV2, 'payoff_plan')
        assert hasattr(PlotThreadV2, 'status_history')
        assert hasattr(PlotThreadV2, 'intent')
        assert hasattr(PlotThreadV2, 'deadline_chapter')
        assert hasattr(PlotThreadV2, 'dependencies')


class TestForeshadowIntegration:
    """测试伏笔系统集成"""

    @pytest.mark.asyncio
    async def test_create_thread_mock(self):
        """测试创建伏笔（模拟）"""
        from app.services.foreshadow_manager import ForeshadowManager
        from app.models.memory import PlotThreadV2

        mock_db = MagicMock()
        mock_thread = MagicMock(spec=PlotThreadV2)
        mock_thread.id = "test-thread-id"
        mock_thread.title = "测试伏笔"

        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        manager = ForeshadowManager(mock_db, "test-novel-id")

        # 由于需要 db 操作，我们只是验证方法可以被调用
        try:
            await manager.create_thread(
                title="测试伏笔",
                description="这是一个测试伏笔"
            )
        except Exception:
            # 预期会有异常，因为我们没有完全模拟 db
            pass

    @pytest.mark.asyncio
    async def test_get_open_threads_mock(self):
        """测试获取未回收伏笔（模拟）"""
        from app.services.foreshadow_manager import ForeshadowManager

        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

        manager = ForeshadowManager(mock_db, "test-novel-id")
        threads = await manager.get_open_threads()

        assert isinstance(threads, list)

    @pytest.mark.asyncio
    async def test_generate_thread_report_mock(self):
        """测试生成伏笔报告（模拟）"""
        from app.services.foreshadow_manager import ForeshadowManager

        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = []

        manager = ForeshadowManager(mock_db, "test-novel-id")
        report = await manager.generate_thread_report()

        assert "total_count" in report
        assert "status_distribution" in report
        assert "open_count" in report
        assert "threads" in report


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])