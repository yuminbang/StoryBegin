"""
LangGraph Checkpointer Module
实现 State 持久化，支持断点续写
"""

import os
import logging
import asyncio
import aiosqlite
from typing import Optional, Tuple
from pathlib import Path

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.checkpoint.base import BaseCheckpointSaver

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class AiosqliteConnectionWrapper:
    """
    包装 aiosqlite.Connection 以添加 is_alive() 方法

    解决 langgraph-checkpoint-sqlite 2.x 版本兼容性问题
    """

    def __init__(self, conn: aiosqlite.Connection):
        self._conn = conn
        self._closed = False

    def is_alive(self) -> bool:
        """检查连接是否存活"""
        return not self._closed

    def __getattr__(self, name):
        """代理所有其他属性到原始连接"""
        return getattr(self._conn, name)

    async def close(self):
        """关闭连接"""
        self._closed = True
        await self._conn.close()


# 全局 checkpointer 上下文和实例
_checkpointer_context = None
_checkpointer: Optional[AsyncSqliteSaver] = None
_checkpoint_db_path: Optional[str] = None
_checkpoint_conn: Optional[AiosqliteConnectionWrapper] = None
_init_lock = asyncio.Lock()


def _get_checkpoint_db_path() -> str:
    """获取 checkpoint 数据库路径"""
    settings = get_settings()

    if settings.IS_DESKTOP:
        db_path = settings.DESKTOP_DB_PATH
        checkpoint_db = db_path.replace('.db', '_checkpoints.db')
    else:
        checkpoint_db = os.getenv(
            "CHECKPOINT_DB_PATH",
            "./data/checkpoints.db"
        )

    # 确保目录存在
    checkpoint_dir = os.path.dirname(checkpoint_db)
    if checkpoint_dir:
        Path(checkpoint_dir).mkdir(parents=True, exist_ok=True)

    return checkpoint_db


async def init_checkpointer() -> Tuple[AiosqliteConnectionWrapper, AsyncSqliteSaver]:
    """
    初始化 Checkpointer

    Returns:
        Tuple[connection, checkpointer]: 连接对象和 checkpointer 实例
    """
    global _checkpointer, _checkpoint_db_path, _checkpoint_conn

    async with _init_lock:
        if _checkpointer is not None:
            return _checkpoint_conn, _checkpointer

        _checkpoint_db_path = _get_checkpoint_db_path()
        logger.info(f"Initializing AsyncSqliteSaver with path: {_checkpoint_db_path}")

        try:
            # 创建连接
            conn = await aiosqlite.connect(_checkpoint_db_path)

            # 包装连接以添加 is_alive 方法
            _checkpoint_conn = AiosqliteConnectionWrapper(conn)

            # 创建 checkpointer
            _checkpointer = AsyncSqliteSaver(_checkpoint_conn)

            # 初始化数据库表
            await _checkpointer.setup()

            logger.info("Checkpointer initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize checkpointer: {e}")
            _checkpoint_conn = None
            _checkpointer = None
            raise

    return _checkpoint_conn, _checkpointer


async def get_checkpointer() -> AsyncSqliteSaver:
    """
    获取 Checkpointer 实例

    如果未初始化，会自动初始化

    Returns:
        AsyncSqliteSaver: 异步 Checkpointer 实例
    """
    global _checkpointer

    if _checkpointer is None:
        await init_checkpointer()

    return _checkpointer


async def close_checkpointer():
    """
    关闭 Checkpointer 并清理资源
    """
    global _checkpoint_conn, _checkpointer

    async with _init_lock:
        if _checkpoint_conn is not None:
            try:
                await _checkpoint_conn.close()
            except Exception as e:
                logger.warning(f"Error closing checkpointer: {e}")

        _checkpoint_conn = None
        _checkpointer = None
        logger.info("Checkpointer closed")


def reset_checkpointer():
    """
    重置 Checkpointer 实例（用于测试）
    """
    global _checkpoint_conn, _checkpointer
    _checkpoint_conn = None
    _checkpointer = None


async def get_checkpoint_state(thread_id: str) -> Optional[dict]:
    """
    获取指定线程的检查点状态

    Args:
        thread_id: 线程ID

    Returns:
        状态字典，如果不存在返回 None
    """
    checkpointer = await get_checkpointer()
    config = {"configurable": {"thread_id": thread_id}}

    checkpoint_tuple = await checkpointer.aget_tuple(config)

    if checkpoint_tuple is None:
        return None

    return checkpoint_tuple.checkpoint


async def delete_checkpoint_thread(thread_id: str):
    """
    删除指定线程的所有检查点

    Args:
        thread_id: 线程ID
    """
    checkpointer = await get_checkpointer()
    await checkpointer.adelete_thread(thread_id)
    logger.info(f"Deleted checkpoint thread: {thread_id}")


async def list_checkpoint_threads(limit: int = 100) -> list:
    """
    列出所有检查点线程

    Args:
        limit: 最大返回数量

    Returns:
        线程ID列表
    """
    checkpointer = await get_checkpointer()
    threads = []

    async for checkpoint_tuple in checkpointer.alist(None, limit=limit):
        thread_id = checkpoint_tuple.config.get("configurable", {}).get("thread_id")
        if thread_id and thread_id not in threads:
            threads.append(thread_id)

    return threads