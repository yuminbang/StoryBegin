"""
Creation Chain Log - 创作链路日志模型

记录创作过程中的关键信息：
- 智能体决策
- 工具调用
- 伏笔处理
- 字数检查
- 爽点记录
"""

from sqlalchemy import Column, String, Text, JSON, DateTime, Integer, Float, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from ..core.database import Base
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any


def generate_uuid():
    return str(uuid.uuid4())


class CreationChainLog(Base):
    """
    创作链路日志

    记录创作过程中的每一步操作
    """
    __tablename__ = "creation_chain_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), index=True, nullable=False)
    chapter_id = Column(String(36), index=True, nullable=True)
    task_id = Column(String(36), index=True, nullable=True)  # 关联 agent task

    # 日志类型
    log_type = Column(String(50), nullable=False)  # decision / tool_call / foreshadow / word_count / cool_point / style

    # 智能体信息
    agent_name = Column(String(50), nullable=True)  # 使用的智能体
    agent_action = Column(String(100), nullable=True)  # 智能体动作

    # 内容
    title = Column(String(255), nullable=True)  # 日志标题
    description = Column(Text, nullable=True)  # 描述
    details = Column(JSON, nullable=True)  # 详细信息

    # 工具调用信息
    tool_name = Column(String(100), nullable=True)
    tool_input = Column(JSON, nullable=True)
    tool_output = Column(Text, nullable=True)
    tool_status = Column(String(20), nullable=True)  # success / failed / pending

    # 伏笔信息
    foreshadow_id = Column(String(36), nullable=True)
    foreshadow_action = Column(String(20), nullable=True)  # create / strengthen / payoff / close
    foreshadow_title = Column(String(255), nullable=True)

    # 字数信息
    word_count = Column(Integer, nullable=True)
    target_word_count = Column(Integer, nullable=True)
    word_count_status = Column(String(20), nullable=True)  # achieved / insufficient

    # 爽点信息
    cool_point_type = Column(String(50), nullable=True)
    cool_point_score = Column(Float, nullable=True)

    # 风格信息
    style_name = Column(String(100), nullable=True)
    style_intensity = Column(Float, nullable=True)

    # 时间信息
    duration_ms = Column(Integer, nullable=True)  # 执行耗时（毫秒）

    # 状态
    is_success = Column(Boolean, default=True)
    error_message = Column(Text, nullable=True)

    # 排序
    sequence = Column(Integer, default=0)  # 执行顺序

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 关系
    # novel = relationship("Novel", back_populates="creation_chain_logs")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "novel_id": self.novel_id,
            "chapter_id": self.chapter_id,
            "task_id": self.task_id,
            "log_type": self.log_type,
            "agent_name": self.agent_name,
            "agent_action": self.agent_action,
            "title": self.title,
            "description": self.description,
            "details": self.details,
            "tool_name": self.tool_name,
            "tool_input": self.tool_input,
            "tool_output": self.tool_output,
            "tool_status": self.tool_status,
            "foreshadow_id": self.foreshadow_id,
            "foreshadow_action": self.foreshadow_action,
            "foreshadow_title": self.foreshadow_title,
            "word_count": self.word_count,
            "target_word_count": self.target_word_count,
            "word_count_status": self.word_count_status,
            "cool_point_type": self.cool_point_type,
            "cool_point_score": self.cool_point_score,
            "style_name": self.style_name,
            "style_intensity": self.style_intensity,
            "duration_ms": self.duration_ms,
            "is_success": self.is_success,
            "error_message": self.error_message,
            "sequence": self.sequence,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class LogType:
    """日志类型常量"""
    DECISION = "decision"          # 智能体决策
    TOOL_CALL = "tool_call"        # 工具调用
    FORESHADOW = "foreshadow"      # 伏笔处理
    WORD_COUNT = "word_count"      # 字数检查
    COOL_POINT = "cool_point"      # 爽点记录
    STYLE = "style"                # 风格应用
    ERROR = "error"                # 错误记录
    PROGRESS = "progress"          # 进度更新


class CreationChainService:
    """
    创作链路服务

    提供日志记录、查询等功能
    """

    def __init__(self, db):
        self.db = db

    def log_decision(
        self,
        novel_id: str,
        agent_name: str,
        decision: str,
        reasoning: str = None,
        chapter_id: str = None,
        task_id: str = None,
        sequence: int = 0
    ) -> CreationChainLog:
        """
        记录智能体决策

        Args:
            novel_id: 小说ID
            agent_name: 智能体名称
            decision: 决策内容
            reasoning: 决策理由
            chapter_id: 章节ID
            task_id: 任务ID
            sequence: 序号
        """
        log = CreationChainLog(
            novel_id=novel_id,
            chapter_id=chapter_id,
            task_id=task_id,
            log_type=LogType.DECISION,
            agent_name=agent_name,
            agent_action=decision,
            title=f"[{agent_name}] 决策: {decision}",
            description=reasoning,
            sequence=sequence
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def log_tool_call(
        self,
        novel_id: str,
        tool_name: str,
        tool_input: Dict,
        tool_output: str,
        tool_status: str = "success",
        agent_name: str = None,
        chapter_id: str = None,
        task_id: str = None,
        duration_ms: int = None,
        sequence: int = 0
    ) -> CreationChainLog:
        """
        记录工具调用
        """
        log = CreationChainLog(
            novel_id=novel_id,
            chapter_id=chapter_id,
            task_id=task_id,
            log_type=LogType.TOOL_CALL,
            agent_name=agent_name,
            tool_name=tool_name,
            tool_input=tool_input,
            tool_output=tool_output[:2000] if tool_output else None,  # 截断过长的输出
            tool_status=tool_status,
            duration_ms=duration_ms,
            title=f"调用工具: {tool_name}",
            sequence=sequence
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def log_foreshadow(
        self,
        novel_id: str,
        foreshadow_id: str,
        action: str,
        foreshadow_title: str,
        agent_name: str = None,
        chapter_id: str = None,
        task_id: str = None,
        sequence: int = 0
    ) -> CreationChainLog:
        """
        记录伏笔处理
        """
        action_labels = {
            "create": "埋设伏笔",
            "strengthen": "强化伏笔",
            "payoff": "回收伏笔",
            "close": "关闭伏笔"
        }

        log = CreationChainLog(
            novel_id=novel_id,
            chapter_id=chapter_id,
            task_id=task_id,
            log_type=LogType.FORESHADOW,
            agent_name=agent_name,
            foreshadow_id=foreshadow_id,
            foreshadow_action=action,
            foreshadow_title=foreshadow_title,
            title=f"{action_labels.get(action, action)}: {foreshadow_title}",
            sequence=sequence
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def log_word_count(
        self,
        novel_id: str,
        word_count: int,
        target_word_count: int,
        chapter_id: str = None,
        task_id: str = None,
        sequence: int = 0
    ) -> CreationChainLog:
        """
        记录字数检查
        """
        status = "achieved" if word_count >= target_word_count else "insufficient"

        log = CreationChainLog(
            novel_id=novel_id,
            chapter_id=chapter_id,
            task_id=task_id,
            log_type=LogType.WORD_COUNT,
            word_count=word_count,
            target_word_count=target_word_count,
            word_count_status=status,
            title=f"字数检查: {word_count}/{target_word_count} {'✓' if status == 'achieved' else '✗'}",
            sequence=sequence
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def log_cool_point(
        self,
        novel_id: str,
        cool_point_type: str,
        cool_point_score: float,
        description: str = None,
        chapter_id: str = None,
        task_id: str = None,
        sequence: int = 0
    ) -> CreationChainLog:
        """
        记录爽点
        """
        log = CreationChainLog(
            novel_id=novel_id,
            chapter_id=chapter_id,
            task_id=task_id,
            log_type=LogType.COOL_POINT,
            cool_point_type=cool_point_type,
            cool_point_score=cool_point_score,
            title=f"爽点: {cool_point_type} (评分: {cool_point_score})",
            description=description,
            sequence=sequence
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def log_style(
        self,
        novel_id: str,
        style_name: str,
        style_intensity: float,
        chapter_id: str = None,
        task_id: str = None,
        sequence: int = 0
    ) -> CreationChainLog:
        """
        记录风格应用
        """
        log = CreationChainLog(
            novel_id=novel_id,
            chapter_id=chapter_id,
            task_id=task_id,
            log_type=LogType.STYLE,
            style_name=style_name,
            style_intensity=style_intensity,
            title=f"应用风格: {style_name} (强度: {style_intensity})",
            sequence=sequence
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def get_chapter_chain(self, chapter_id: str) -> List[CreationChainLog]:
        """
        获取章节的创作链路
        """
        return self.db.query(CreationChainLog).filter(
            CreationChainLog.chapter_id == chapter_id
        ).order_by(CreationChainLog.sequence).all()

    def get_novel_chain(
        self,
        novel_id: str,
        limit: int = 100,
        log_types: List[str] = None
    ) -> List[CreationChainLog]:
        """
        获取小说的创作链路
        """
        query = self.db.query(CreationChainLog).filter(
            CreationChainLog.novel_id == novel_id
        )

        if log_types:
            query = query.filter(CreationChainLog.log_type.in_(log_types))

        return query.order_by(
            CreationChainLog.created_at.desc()
        ).limit(limit).all()

    def get_task_chain(self, task_id: str) -> List[CreationChainLog]:
        """
        获取任务创作链路
        """
        return self.db.query(CreationChainLog).filter(
            CreationChainLog.task_id == task_id
        ).order_by(CreationChainLog.sequence).all()

    def get_chain_summary(self, novel_id: str) -> Dict[str, Any]:
        """
        获取创作链路统计摘要
        """
        logs = self.db.query(CreationChainLog).filter(
            CreationChainLog.novel_id == novel_id
        ).all()

        summary = {
            "total_logs": len(logs),
            "tool_calls": len([l for l in logs if l.log_type == LogType.TOOL_CALL]),
            "foreshadows": len([l for l in logs if l.log_type == LogType.FORESHADOW]),
            "word_count_checks": len([l for l in logs if l.log_type == LogType.WORD_COUNT]),
            "cool_points": len([l for l in logs if l.log_type == LogType.COOL_POINT]),
            "style_applications": len([l for l in logs if l.log_type == LogType.STYLE]),
            "errors": len([l for l in logs if l.log_type == LogType.ERROR]),
            "foreshadow_actions": {
                "created": len([l for l in logs if l.foreshadow_action == "create"]),
                "strengthened": len([l for l in logs if l.foreshadow_action == "strengthen"]),
                "payoff": len([l for l in logs if l.foreshadow_action == "payoff"]),
                "closed": len([l for l in logs if l.foreshadow_action == "close"])
            },
            "word_count_achievement_rate": 0.0
        }

        # 计算字数达标率
        wc_logs = [l for l in logs if l.log_type == LogType.WORD_COUNT]
        if wc_logs:
            achieved = len([l for l in wc_logs if l.word_count_status == "achieved"])
            summary["word_count_achievement_rate"] = achieved / len(wc_logs)

        return summary