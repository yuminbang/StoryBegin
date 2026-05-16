"""
Creation Chain Logger - 创作链路日志记录辅助模块

提供便捷的日志记录函数，供工具调用时使用。
通过 context 变量获取 task_id 和 novel_id。
"""

from typing import Dict, Any, Optional
from app.core.database import SessionLocal
from app.models.creation_chain import CreationChainService, LogType
from app.core.context import current_task_id_ctx, current_novel_id_ctx


def _get_task_id(task_id: Optional[str] = None) -> Optional[str]:
    """获取 task_id，优先使用传入参数，否则从上下文获取"""
    if task_id:
        return task_id
    return current_task_id_ctx.get()


def _get_novel_id(novel_id: Optional[str] = None) -> Optional[str]:
    """获取 novel_id，优先使用传入参数，否则从上下文获取"""
    if novel_id:
        return novel_id
    return current_novel_id_ctx.get()


def log_tool_call(
    novel_id: str,
    tool_name: str,
    tool_input: Dict[str, Any],
    tool_output: str,
    tool_status: str = "success",
    agent_name: str = None,
    chapter_id: str = None,
    task_id: str = None,
    duration_ms: int = None
) -> None:
    """
    记录工具调用日志

    Args:
        novel_id: 小说ID
        tool_name: 工具名称
        tool_input: 工具输入参数
        tool_output: 工具输出结果
        tool_status: 调用状态 (success/failed)
        agent_name: 调用的智能体名称
        chapter_id: 章节ID
        task_id: 任务ID
        duration_ms: 执行耗时(毫秒)
    """
    # 获取实际的 novel_id 和 task_id
    actual_novel_id = _get_novel_id(novel_id)
    actual_task_id = _get_task_id(task_id)

    if not actual_novel_id:
        return

    try:
        with SessionLocal() as db:
            service = CreationChainService(db)
            service.log_tool_call(
                novel_id=actual_novel_id,
                tool_name=tool_name,
                tool_input=tool_input,
                tool_output=tool_output,
                tool_status=tool_status,
                agent_name=agent_name,
                chapter_id=chapter_id,
                task_id=actual_task_id,
                duration_ms=duration_ms
            )
    except Exception as e:
        # 日志记录失败不应影响主流程
        import logging
        logging.getLogger(__name__).warning(f"Failed to log tool call: {e}")


def log_foreshadow_action(
    novel_id: str,
    foreshadow_id: str,
    action: str,
    foreshadow_title: str,
    agent_name: str = None,
    chapter_id: str = None,
    task_id: str = None
) -> None:
    """
    记录伏笔处理日志

    Args:
        novel_id: 小说ID
        foreshadow_id: 伏笔ID
        action: 动作类型 (create/strengthen/payoff/close)
        foreshadow_title: 伏笔标题
        agent_name: 智能体名称
        chapter_id: 章节ID
        task_id: 任务ID
    """
    actual_novel_id = _get_novel_id(novel_id)
    actual_task_id = _get_task_id(task_id)

    if not actual_novel_id:
        return

    try:
        with SessionLocal() as db:
            service = CreationChainService(db)
            service.log_foreshadow(
                novel_id=actual_novel_id,
                foreshadow_id=foreshadow_id,
                action=action,
                foreshadow_title=foreshadow_title,
                agent_name=agent_name,
                chapter_id=chapter_id,
                task_id=actual_task_id
            )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Failed to log foreshadow action: {e}")


def log_word_count_check(
    novel_id: str,
    word_count: int,
    target_word_count: int,
    chapter_id: str = None,
    task_id: str = None
) -> None:
    """
    记录字数检查日志

    Args:
        novel_id: 小说ID
        word_count: 实际字数
        target_word_count: 目标字数
        chapter_id: 章节ID
        task_id: 任务ID
    """
    actual_novel_id = _get_novel_id(novel_id)
    actual_task_id = _get_task_id(task_id)

    if not actual_novel_id:
        return

    try:
        with SessionLocal() as db:
            service = CreationChainService(db)
            service.log_word_count(
                novel_id=actual_novel_id,
                word_count=word_count,
                target_word_count=target_word_count,
                chapter_id=chapter_id,
                task_id=actual_task_id
            )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Failed to log word count check: {e}")


def log_cool_point(
    novel_id: str,
    cool_point_type: str,
    cool_point_score: float,
    description: str = None,
    chapter_id: str = None,
    task_id: str = None
) -> None:
    """
    记录爽点日志

    Args:
        novel_id: 小说ID
        cool_point_type: 爽点类型
        cool_point_score: 评分
        description: 描述
        chapter_id: 章节ID
        task_id: 任务ID
    """
    actual_novel_id = _get_novel_id(novel_id)
    actual_task_id = _get_task_id(task_id)

    if not actual_novel_id:
        return

    try:
        with SessionLocal() as db:
            service = CreationChainService(db)
            service.log_cool_point(
                novel_id=actual_novel_id,
                cool_point_type=cool_point_type,
                cool_point_score=cool_point_score,
                description=description,
                chapter_id=chapter_id,
                task_id=actual_task_id
            )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Failed to log cool point: {e}")


def log_style_application(
    novel_id: str,
    style_name: str,
    style_intensity: float,
    chapter_id: str = None,
    task_id: str = None
) -> None:
    """
    记录风格应用日志

    Args:
        novel_id: 小说ID
        style_name: 风格名称
        style_intensity: 风格强度
        chapter_id: 章节ID
        task_id: 任务ID
    """
    actual_novel_id = _get_novel_id(novel_id)
    actual_task_id = _get_task_id(task_id)

    if not actual_novel_id:
        return

    try:
        with SessionLocal() as db:
            service = CreationChainService(db)
            service.log_style(
                novel_id=actual_novel_id,
                style_name=style_name,
                style_intensity=style_intensity,
                chapter_id=chapter_id,
                task_id=actual_task_id
            )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Failed to log style application: {e}")


def log_agent_decision(
    novel_id: str,
    agent_name: str,
    decision: str,
    reasoning: str = None,
    chapter_id: str = None,
    task_id: str = None
) -> None:
    """
    记录智能体决策日志

    Args:
        novel_id: 小说ID
        agent_name: 智能体名称
        decision: 决策内容
        reasoning: 决策理由
        chapter_id: 章节ID
        task_id: 任务ID
    """
    actual_novel_id = _get_novel_id(novel_id)
    actual_task_id = _get_task_id(task_id)

    if not actual_novel_id:
        return

    try:
        with SessionLocal() as db:
            service = CreationChainService(db)
            service.log_decision(
                novel_id=actual_novel_id,
                agent_name=agent_name,
                decision=decision,
                reasoning=reasoning,
                chapter_id=chapter_id,
                task_id=actual_task_id
            )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Failed to log agent decision: {e}")