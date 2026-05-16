"""
Tests for LangGraph State Checkpointer Module (A1)

验证断点续写功能
"""

import pytest
import os
import asyncio
from unittest.mock import patch, MagicMock

# 设置测试环境 - 使用内存数据库
os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


class TestCheckpointer:
    """Checkpointer 模块测试"""

    def test_import_checkpointer_module(self):
        """测试导入 checkpointer 模块"""
        from app.services.checkpointer import get_checkpointer, init_checkpointer
        assert get_checkpointer is not None
        assert init_checkpointer is not None

    @pytest.mark.asyncio
    async def test_init_checkpointer(self):
        """测试初始化 checkpointer"""
        from app.services.checkpointer import init_checkpointer, reset_checkpointer

        # 重置
        reset_checkpointer()

        # 初始化
        ctx, checkpointer = await init_checkpointer()

        assert ctx is not None
        assert checkpointer is not None

        # 清理
        from app.services.checkpointer import close_checkpointer
        await close_checkpointer()

    @pytest.mark.asyncio
    async def test_get_checkpointer(self):
        """测试获取 checkpointer"""
        from app.services.checkpointer import get_checkpointer, reset_checkpointer, close_checkpointer

        reset_checkpointer()

        checkpointer = await get_checkpointer()
        assert checkpointer is not None

        # 再次获取应该是同一个实例
        checkpointer2 = await get_checkpointer()
        assert checkpointer is checkpointer2

        await close_checkpointer()

    @pytest.mark.asyncio
    async def test_checkpointer_has_required_methods(self):
        """测试 checkpointer 具有必要的方法"""
        from app.services.checkpointer import get_checkpointer, reset_checkpointer, close_checkpointer

        reset_checkpointer()
        checkpointer = await get_checkpointer()

        # 检查必要方法存在
        assert hasattr(checkpointer, 'aget')
        assert hasattr(checkpointer, 'aput')
        assert hasattr(checkpointer, 'alist')
        assert hasattr(checkpointer, 'aget_tuple')

        await close_checkpointer()

    @pytest.mark.asyncio
    async def test_get_checkpoint_state_empty(self):
        """测试获取不存在的检查点状态"""
        from app.services.checkpointer import (
            get_checkpoint_state,
            reset_checkpointer,
            close_checkpointer
        )

        reset_checkpointer()

        # 获取不存在的线程状态
        state = await get_checkpoint_state("non-existent-thread")
        assert state is None

        await close_checkpointer()

    @pytest.mark.asyncio
    async def test_list_checkpoint_threads_empty(self):
        """测试列出空的检查点线程"""
        from app.services.checkpointer import (
            list_checkpoint_threads,
            reset_checkpointer,
            close_checkpointer
        )

        reset_checkpointer()

        threads = await list_checkpoint_threads()
        assert isinstance(threads, list)

        await close_checkpointer()


class TestWorkflowWithPersistence:
    """测试工作流持久化集成"""

    def test_create_workflow_graph(self):
        """测试创建工作流图"""
        from app.services.agent.workflow import create_workflow_graph

        # 应该不抛出异常
        workflow = create_workflow_graph()
        assert workflow is not None

    def test_create_workflow_sync(self):
        """测试同步创建工作流（内存版）"""
        from app.services.agent.workflow import create_workflow

        # 应该不抛出异常
        app = create_workflow()
        assert app is not None

    @pytest.mark.asyncio
    async def test_get_workflow_async(self):
        """测试异步获取持久化工作流"""
        from app.services.agent.workflow import get_workflow, close_workflow
        from app.services.checkpointer import reset_checkpointer

        reset_checkpointer()

        # 获取工作流
        workflow = await get_workflow()
        assert workflow is not None

        # 再次获取应该是同一个实例
        workflow2 = await get_workflow()
        assert workflow is workflow2

        await close_workflow()


class TestCheckpointRecovery:
    """测试断点续写恢复"""

    def test_recovery_functions_exist(self):
        """测试恢复函数存在"""
        from app.services.checkpointer import (
            get_checkpoint_state,
            delete_checkpoint_thread,
            list_checkpoint_threads,
            close_checkpointer
        )

        assert callable(get_checkpoint_state)
        assert callable(delete_checkpoint_thread)
        assert callable(list_checkpoint_threads)
        assert callable(close_checkpointer)


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])