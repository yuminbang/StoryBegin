"""
Tests for Workflow Orchestrator (D1)

测试端到端工作流：
- 单章节写作流程
- 多章节连写
- 重试机制
- 进度跟踪
- 异常处理
"""

import pytest
import os
import asyncio
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from datetime import datetime

os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


@pytest.fixture
def mock_db_session():
    """创建模拟数据库会话"""
    session = Mock()
    return session


@pytest.fixture
def orchestrator_config():
    """创建测试配置"""
    from app.services.workflow_orchestrator import WorkflowConfig, RetryStrategy
    return WorkflowConfig(
        max_retries=2,
        retry_strategy=RetryStrategy.IMMEDIATE,
        timeout_per_stage=10,
        continue_on_error=False
    )


class TestWorkflowStages:
    """测试工作流阶段"""

    def test_workflow_stage_enum(self):
        """测试阶段枚举"""
        from app.services.workflow_orchestrator import WorkflowStage

        assert WorkflowStage.PREFLIGHT.value == "preflight"
        assert WorkflowStage.PLANNING.value == "planning"
        assert WorkflowStage.WRITING.value == "writing"
        assert WorkflowStage.REVIEWING.value == "reviewing"
        assert WorkflowStage.EDITING.value == "editing"
        assert WorkflowStage.POSTMORTEM.value == "postmortem"
        assert WorkflowStage.COMPLETED.value == "completed"
        assert WorkflowStage.FAILED.value == "failed"


class TestWorkflowProgress:
    """测试进度跟踪"""

    def test_progress_creation(self):
        """测试创建进度"""
        from app.services.workflow_orchestrator import WorkflowProgress, WorkflowStage

        progress = WorkflowProgress(
            novel_id="novel_1",
            chapter_number=1,
            current_stage=WorkflowStage.PREFLIGHT
        )

        assert progress.novel_id == "novel_1"
        assert progress.chapter_number == 1
        assert progress.current_stage == WorkflowStage.PREFLIGHT
        assert progress.completed_stages == 0
        assert progress.total_stages == 5

    def test_progress_percent(self):
        """测试进度百分比"""
        from app.services.workflow_orchestrator import WorkflowProgress, WorkflowStage

        progress = WorkflowProgress(
            novel_id="novel_1",
            chapter_number=1,
            current_stage=WorkflowStage.WRITING,
            completed_stages=2
        )

        assert progress.progress_percent == 40.0

    def test_progress_duration(self):
        """测试耗时计算"""
        from app.services.workflow_orchestrator import WorkflowProgress, WorkflowStage
        import time

        progress = WorkflowProgress(
            novel_id="novel_1",
            chapter_number=1,
            current_stage=WorkflowStage.PREFLIGHT
        )

        # 模拟时间流逝
        time.sleep(0.1)
        duration = progress.duration_seconds
        assert duration >= 0.1

    def test_progress_to_dict(self):
        """测试进度序列化"""
        from app.services.workflow_orchestrator import WorkflowProgress, WorkflowStage

        progress = WorkflowProgress(
            novel_id="novel_1",
            chapter_number=1,
            current_stage=WorkflowStage.WRITING,
            completed_stages=2
        )
        progress.metrics["test"] = "value"

        d = progress.to_dict()

        assert d["novel_id"] == "novel_1"
        assert d["chapter_number"] == 1
        assert d["current_stage"] == "writing"
        assert d["progress_percent"] == 40.0
        assert d["metrics"]["test"] == "value"


class TestRetryStrategy:
    """测试重试策略"""

    def test_retry_delay_none(self):
        """测试无重试延迟"""
        from app.services.workflow_orchestrator import RetryStrategy, WorkflowConfig, WorkflowOrchestrator

        config = WorkflowConfig(retry_strategy=RetryStrategy.NONE)
        orchestrator = WorkflowOrchestrator(Mock(), "novel_1", config)

        assert orchestrator._get_retry_delay(0) == 0
        assert orchestrator._get_retry_delay(1) == 0

    def test_retry_delay_immediate(self):
        """测试立即重试"""
        from app.services.workflow_orchestrator import RetryStrategy, WorkflowConfig, WorkflowOrchestrator

        config = WorkflowConfig(retry_strategy=RetryStrategy.IMMEDIATE)
        orchestrator = WorkflowOrchestrator(Mock(), "novel_1", config)

        assert orchestrator._get_retry_delay(1) == 0

    def test_retry_delay_linear(self):
        """测试线性重试"""
        from app.services.workflow_orchestrator import RetryStrategy, WorkflowConfig, WorkflowOrchestrator

        config = WorkflowConfig(
            retry_strategy=RetryStrategy.LINEAR,
            retry_delay_base=2.0
        )
        orchestrator = WorkflowOrchestrator(Mock(), "novel_1", config)

        assert orchestrator._get_retry_delay(1) == 2.0
        assert orchestrator._get_retry_delay(2) == 4.0
        assert orchestrator._get_retry_delay(3) == 6.0

    def test_retry_delay_exponential(self):
        """测试指数重试"""
        from app.services.workflow_orchestrator import RetryStrategy, WorkflowConfig, WorkflowOrchestrator

        config = WorkflowConfig(
            retry_strategy=RetryStrategy.EXPONENTIAL,
            retry_delay_base=2.0
        )
        orchestrator = WorkflowOrchestrator(Mock(), "novel_1", config)

        assert orchestrator._get_retry_delay(1) == 2.0
        assert orchestrator._get_retry_delay(2) == 4.0
        assert orchestrator._get_retry_delay(3) == 8.0


class TestExecuteStage:
    """测试阶段执行"""

    @pytest.mark.asyncio
    async def test_execute_stage_success(self, mock_db_session, orchestrator_config):
        """测试成功执行阶段"""
        from app.services.workflow_orchestrator import WorkflowOrchestrator, WorkflowStage

        orchestrator = WorkflowOrchestrator(mock_db_session, "novel_1", orchestrator_config)

        async def success_func():
            return {"data": "success"}

        result = await orchestrator.execute_stage(
            WorkflowStage.PREFLIGHT,
            success_func,
            1
        )

        assert result["success"] is True
        assert result["result"]["data"] == "success"

    @pytest.mark.asyncio
    async def test_execute_stage_with_retry(self, mock_db_session):
        """测试重试机制"""
        from app.services.workflow_orchestrator import (
            WorkflowOrchestrator, WorkflowStage, WorkflowConfig, RetryStrategy
        )

        config = WorkflowConfig(
            max_retries=3,
            retry_strategy=RetryStrategy.IMMEDIATE
        )
        orchestrator = WorkflowOrchestrator(mock_db_session, "novel_1", config)

        call_count = 0

        async def fail_then_succeed():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise Exception("Temporary error")
            return {"data": "success"}

        result = await orchestrator.execute_stage(
            WorkflowStage.WRITING,
            fail_then_succeed,
            1
        )

        assert result["success"] is True
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_execute_stage_all_retries_failed(self, mock_db_session, orchestrator_config):
        """测试所有重试失败"""
        from app.services.workflow_orchestrator import WorkflowOrchestrator, WorkflowStage

        orchestrator = WorkflowOrchestrator(mock_db_session, "novel_1", orchestrator_config)

        async def always_fail():
            raise Exception("Permanent error")

        result = await orchestrator.execute_stage(
            WorkflowStage.REVIEWING,
            always_fail,
            1
        )

        assert result["success"] is False
        assert "Permanent error" in result["error"]

    @pytest.mark.asyncio
    async def test_execute_stage_timeout(self, mock_db_session):
        """测试超时"""
        from app.services.workflow_orchestrator import WorkflowOrchestrator, WorkflowStage, WorkflowConfig

        config = WorkflowConfig(timeout_per_stage=1)
        orchestrator = WorkflowOrchestrator(mock_db_session, "novel_1", config)

        async def slow_func():
            await asyncio.sleep(5)
            return {"data": "success"}

        result = await orchestrator.execute_stage(
            WorkflowStage.WRITING,
            slow_func,
            1
        )

        assert result["success"] is False
        assert "timeout" in result["error"].lower()


class TestEventCallbacks:
    """测试事件回调"""

    @pytest.mark.asyncio
    async def test_on_stage_complete_callback(self, mock_db_session, orchestrator_config):
        """测试阶段完成回调"""
        from app.services.workflow_orchestrator import WorkflowOrchestrator, WorkflowStage

        orchestrator = WorkflowOrchestrator(mock_db_session, "novel_1", orchestrator_config)

        callback_called = []
        stage_received = []

        async def callback(progress, stage, result):
            callback_called.append(True)
            stage_received.append(stage)

        orchestrator.on("on_stage_complete", callback)

        async def success_func():
            return {"data": "test"}

        await orchestrator.execute_stage(WorkflowStage.PREFLIGHT, success_func, 1)

        assert len(callback_called) == 1
        assert stage_received[0] == WorkflowStage.PREFLIGHT

    @pytest.mark.asyncio
    async def test_on_error_callback(self, mock_db_session, orchestrator_config):
        """测试错误回调"""
        from app.services.workflow_orchestrator import WorkflowOrchestrator, WorkflowStage

        orchestrator = WorkflowOrchestrator(mock_db_session, "novel_1", orchestrator_config)

        errors = []

        async def callback(progress, stage, error):
            errors.append(error)

        orchestrator.on("on_error", callback)

        async def fail_func():
            raise Exception("Test error")

        await orchestrator.execute_stage(WorkflowStage.WRITING, fail_func, 1)

        assert len(errors) == 1
        assert "Test error" in errors[0]


class TestWriteChapter:
    """测试章节写作"""

    @pytest.mark.asyncio
    async def test_write_chapter_flow(self, mock_db_session, orchestrator_config):
        """测试章节写作流程"""
        from app.services.workflow_orchestrator import WorkflowOrchestrator, WorkflowStage

        orchestrator = WorkflowOrchestrator(mock_db_session, "novel_1", orchestrator_config)

        # 直接测试 execute_stage 的流程，避免复杂的 mock
        async def mock_preflight():
            return {"constraints": {}}

        async def mock_planning():
            return {"beats": []}

        async def mock_writing():
            return {"content": "测试章节内容" * 100}

        async def mock_reviewing():
            return {"success": True, "needs_edit": False}

        async def mock_postmortem():
            return {}

        # 测试各阶段执行
        result = await orchestrator.execute_stage(WorkflowStage.PREFLIGHT, mock_preflight, 1)
        assert result["success"] is True

        result = await orchestrator.execute_stage(WorkflowStage.PLANNING, mock_planning, 1)
        assert result["success"] is True

        result = await orchestrator.execute_stage(WorkflowStage.WRITING, mock_writing, 1)
        assert result["success"] is True


class TestWriteMultipleChapters:
    """测试多章节连写"""

    @pytest.mark.asyncio
    async def test_write_multiple_chapters(self, mock_db_session, orchestrator_config):
        """测试多章节连续写作"""
        from app.services.workflow_orchestrator import WorkflowOrchestrator

        orchestrator = WorkflowOrchestrator(mock_db_session, "novel_1", orchestrator_config)

        # Mock write_chapter
        with patch.object(orchestrator, 'write_chapter', new_callable=AsyncMock) as mock_write:
            mock_write.return_value = {
                "success": True,
                "content": "测试内容",
                "chapter_number": 1
            }

            results = await orchestrator.write_multiple_chapters(
                start_chapter=1,
                end_chapter=3,
                word_budget_per_chapter=3000
            )

            assert results["total_chapters"] == 3
            assert results["completed_chapters"] == 3
            assert len(results["chapters"]) == 3
            assert results["success_rate"] == 1.0

    @pytest.mark.asyncio
    async def test_write_multiple_chapters_partial_failure(self, mock_db_session, orchestrator_config):
        """测试部分章节失败"""
        from app.services.workflow_orchestrator import WorkflowOrchestrator

        orchestrator = WorkflowOrchestrator(mock_db_session, "novel_1", orchestrator_config)

        call_count = 0

        async def mock_write_chapter(chapter_number, **kwargs):
            nonlocal call_count
            call_count += 1
            if chapter_number == 2:
                return {"success": False, "error": "Failed", "chapter_number": chapter_number}
            return {"success": True, "content": "内容", "chapter_number": chapter_number}

        with patch.object(orchestrator, 'write_chapter', side_effect=mock_write_chapter):
            results = await orchestrator.write_multiple_chapters(
                start_chapter=1,
                end_chapter=3,
                word_budget_per_chapter=3000
            )

            assert results["completed_chapters"] == 2
            assert len(results["failed_chapters"]) == 1
            assert results["failed_chapters"][0]["chapter_number"] == 2


class TestWorkflowMonitor:
    """测试工作流监控"""

    def test_monitor_registration(self):
        """测试监控器注册"""
        from app.services.workflow_orchestrator import WorkflowMonitor, WorkflowOrchestrator

        monitor = WorkflowMonitor()
        orchestrator = WorkflowOrchestrator(Mock(), "novel_1")

        monitor.register("novel_1", orchestrator)

        assert "novel_1" in monitor._workflows

    def test_monitor_get_metrics(self):
        """测试获取指标"""
        from app.services.workflow_orchestrator import WorkflowMonitor

        monitor = WorkflowMonitor()
        monitor._metrics["novel_1"] = [
            {"stage": "writing", "event": "complete"},
            {"stage": "writing", "event": "error"}
        ]

        metrics = monitor.get_metrics("novel_1")

        assert len(metrics) == 2

    def test_monitor_get_summary(self):
        """测试汇总统计"""
        from app.services.workflow_orchestrator import WorkflowMonitor

        monitor = WorkflowMonitor()
        monitor._metrics["novel_1"] = [
            {"stage": "writing", "event": "complete", "duration": 1.0},
            {"stage": "writing", "event": "complete", "duration": 2.0},
            {"stage": "writing", "event": "error", "duration": 1.5}
        ]

        summary = monitor.get_summary("novel_1")

        assert summary["total_events"] == 3
        assert summary["stages"]["writing"]["count"] == 3
        assert summary["stages"]["writing"]["errors"] == 1
        assert summary["error_rate"] == 1/3


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])