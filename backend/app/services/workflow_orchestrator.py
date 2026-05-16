"""
End-to-End Workflow Orchestrator - 端到端工作流编排器

实现：
- 完整的章节写作流程编排
- 异常处理和重试机制
- 进度跟踪和日志记录
- 50+章连写支持
"""

import os
import logging
import asyncio
from typing import Optional, Dict, Any, List, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import json

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class WorkflowStage(Enum):
    """工作流阶段"""
    PREFLIGHT = "preflight"
    PLANNING = "planning"
    WRITING = "writing"
    REVIEWING = "reviewing"
    EDITING = "editing"
    POSTMORTEM = "postmortem"
    COMPLETED = "completed"
    FAILED = "failed"


class RetryStrategy(Enum):
    """重试策略"""
    NONE = "none"
    IMMEDIATE = "immediate"
    EXPONENTIAL = "exponential"
    LINEAR = "linear"


@dataclass
class WorkflowProgress:
    """工作流进度"""
    novel_id: str
    chapter_number: int
    current_stage: WorkflowStage
    total_stages: int = 5
    completed_stages: int = 0
    started_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    errors: List[Dict[str, Any]] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)

    @property
    def progress_percent(self) -> float:
        """进度百分比"""
        return (self.completed_stages / self.total_stages) * 100

    @property
    def duration_seconds(self) -> float:
        """耗时（秒）"""
        end = self.completed_at or datetime.now()
        return (end - self.started_at).total_seconds()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "novel_id": self.novel_id,
            "chapter_number": self.chapter_number,
            "current_stage": self.current_stage.value,
            "progress_percent": self.progress_percent,
            "duration_seconds": self.duration_seconds,
            "errors": self.errors,
            "metrics": self.metrics
        }


@dataclass
class WorkflowConfig:
    """工作流配置"""
    max_retries: int = 3
    retry_strategy: RetryStrategy = RetryStrategy.EXPONENTIAL
    retry_delay_base: float = 2.0
    timeout_per_stage: int = 300  # 5分钟
    enable_logging: bool = True
    enable_metrics: bool = True
    auto_save_progress: bool = True
    continue_on_error: bool = False


class WorkflowOrchestrator:
    """
    工作流编排器

    管理完整的章节写作流程，包括异常处理、重试和进度跟踪
    """

    def __init__(
        self,
        db: Session,
        novel_id: str,
        config: Optional[WorkflowConfig] = None
    ):
        self.db = db
        self.novel_id = novel_id
        self.config = config or WorkflowConfig()
        self._progress: Dict[int, WorkflowProgress] = {}
        self._callbacks: Dict[str, List[Callable]] = {
            "on_stage_start": [],
            "on_stage_complete": [],
            "on_error": [],
            "on_retry": [],
            "on_complete": []
        }

    def on(self, event: str, callback: Callable):
        """注册事件回调"""
        if event in self._callbacks:
            self._callbacks[event].append(callback)

    async def _emit(self, event: str, *args, **kwargs):
        """触发事件回调"""
        for callback in self._callbacks.get(event, []):
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(*args, **kwargs)
                else:
                    callback(*args, **kwargs)
            except Exception as e:
                logger.error(f"Callback error: {e}")

    def _get_retry_delay(self, attempt: int) -> float:
        """计算重试延迟"""
        if self.config.retry_strategy == RetryStrategy.NONE:
            return 0
        elif self.config.retry_strategy == RetryStrategy.IMMEDIATE:
            return 0
        elif self.config.retry_strategy == RetryStrategy.LINEAR:
            return self.config.retry_delay_base * attempt
        elif self.config.retry_strategy == RetryStrategy.EXPONENTIAL:
            return self.config.retry_delay_base ** attempt
        return 0

    async def execute_stage(
        self,
        stage: WorkflowStage,
        stage_func: Callable,
        chapter_number: int,
        *args,
        **kwargs
    ) -> Dict[str, Any]:
        """执行单个阶段，带重试机制"""
        progress = self._progress.get(chapter_number)
        if not progress:
            progress = WorkflowProgress(
                novel_id=self.novel_id,
                chapter_number=chapter_number,
                current_stage=stage
            )
            self._progress[chapter_number] = progress

        progress.current_stage = stage
        await self._emit("on_stage_start", progress, stage)

        last_error = None
        for attempt in range(self.config.max_retries):
            try:
                # 执行阶段
                result = await asyncio.wait_for(
                    stage_func(*args, **kwargs),
                    timeout=self.config.timeout_per_stage
                )

                # 成功
                progress.completed_stages += 1
                progress.metrics[stage.value] = {
                    "attempts": attempt + 1,
                    "success": True,
                    "timestamp": datetime.now().isoformat()
                }

                await self._emit("on_stage_complete", progress, stage, result)
                return {"success": True, "result": result}

            except asyncio.TimeoutError:
                last_error = f"Stage {stage.value} timeout after {self.config.timeout_per_stage}s"
                logger.warning(f"{last_error}, attempt {attempt + 1}")
            except Exception as e:
                last_error = str(e)
                logger.error(f"Stage {stage.value} error: {e}, attempt {attempt + 1}")

            # 重试
            if attempt < self.config.max_retries - 1:
                delay = self._get_retry_delay(attempt + 1)
                await self._emit("on_retry", progress, stage, attempt + 1, delay)
                await asyncio.sleep(delay)

        # 所有重试失败
        error_info = {
            "stage": stage.value,
            "error": last_error,
            "attempts": self.config.max_retries,
            "timestamp": datetime.now().isoformat()
        }
        progress.errors.append(error_info)
        await self._emit("on_error", progress, stage, last_error)

        if not self.config.continue_on_error:
            progress.current_stage = WorkflowStage.FAILED
            return {"success": False, "error": last_error}

        return {"success": False, "error": last_error, "continued": True}

    async def write_chapter(
        self,
        chapter_number: int,
        word_budget: int = 3000,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        完整的章节写作流程

        流程: Preflight → Planning → Writing → Reviewing → Editing → Postmortem
        """
        from app.services.chapter_workflow import (
            PreflightService, BeatSheetService, QAGateService, PostmortemService
        )
        from app.services.agent_service import AgentService

        # 初始化进度
        progress = WorkflowProgress(
            novel_id=self.novel_id,
            chapter_number=chapter_number,
            current_stage=WorkflowStage.PREFLIGHT
        )
        self._progress[chapter_number] = progress

        result = {
            "chapter_number": chapter_number,
            "stages": {},
            "content": None,
            "metrics": {}
        }

        try:
            # 阶段1: Preflight - 写前准备
            preflight_service = PreflightService(self.db, self.novel_id)
            preflight_result = await self.execute_stage(
                WorkflowStage.PREFLIGHT,
                preflight_service.execute,
                chapter_number
            )
            result["stages"]["preflight"] = preflight_result

            if not preflight_result.get("success"):
                return result

            # 阶段2: Planning - Beat Sheet 生成
            beat_service = BeatSheetService(self.db, self.novel_id)
            beat_result = await self.execute_stage(
                WorkflowStage.PLANNING,
                beat_service.generate_beat_sheet,
                chapter_number,
                word_budget
            )
            result["stages"]["planning"] = beat_result

            if not beat_result.get("success"):
                return result

            # 阶段3: Writing - 内容写作
            agent_service = AgentService(self.db, str(context.get("user_id", "")) if context else "")
            write_result = await self.execute_stage(
                WorkflowStage.WRITING,
                agent_service.generate_chapter_content,
                chapter_number,
                beat_result.get("result", {}),
                context or {}
            )
            result["stages"]["writing"] = write_result

            if not write_result.get("success"):
                return result

            result["content"] = write_result.get("result", {}).get("content")

            # 阶段4: Reviewing - QA 检查
            qa_service = QAGateService(self.db, self.novel_id)
            qa_result = await self.execute_stage(
                WorkflowStage.REVIEWING,
                qa_service.execute_qa_check,
                chapter_number,
                result["content"]
            )
            result["stages"]["reviewing"] = qa_result

            # 阶段5: Editing - 润色（如果需要）
            if qa_result.get("success") and qa_result.get("result", {}).get("needs_edit"):
                edit_result = await self.execute_stage(
                    WorkflowStage.EDITING,
                    agent_service.edit_chapter_content,
                    chapter_number,
                    result["content"],
                    qa_result.get("result", {}).get("suggestions", [])
                )
                result["stages"]["editing"] = edit_result
                if edit_result.get("success"):
                    result["content"] = edit_result.get("result", {}).get("content")

            # 阶段6: Postmortem - 复盘沉淀
            postmortem_service = PostmortemService(self.db, self.novel_id)
            postmortem_result = await self.execute_stage(
                WorkflowStage.POSTMORTEM,
                postmortem_service.execute,
                chapter_number,
                result["content"]
            )
            result["stages"]["postmortem"] = postmortem_result

            # 完成
            progress.current_stage = WorkflowStage.COMPLETED
            progress.completed_at = datetime.now()
            progress.metrics["word_count"] = len(result["content"] or "")
            progress.metrics["duration"] = progress.duration_seconds

            await self._emit("on_complete", progress)
            result["success"] = True
            result["progress"] = progress.to_dict()

        except Exception as e:
            logger.error(f"Chapter {chapter_number} workflow failed: {e}")
            progress.current_stage = WorkflowStage.FAILED
            progress.errors.append({
                "stage": "workflow",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            })
            result["success"] = False
            result["error"] = str(e)

        return result

    async def write_multiple_chapters(
        self,
        start_chapter: int,
        end_chapter: int,
        word_budget_per_chapter: int = 3000,
        context: Optional[Dict[str, Any]] = None,
        on_chapter_complete: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        连续写作多章节

        Args:
            start_chapter: 起始章节
            end_chapter: 结束章节
            word_budget_per_chapter: 每章字数预算
            context: 写作上下文
            on_chapter_complete: 单章完成回调
        """
        results = {
            "total_chapters": end_chapter - start_chapter + 1,
            "completed_chapters": 0,
            "failed_chapters": [],
            "chapters": [],
            "total_duration": 0,
            "started_at": datetime.now().isoformat()
        }

        for chapter_number in range(start_chapter, end_chapter + 1):
            logger.info(f"Starting chapter {chapter_number}/{end_chapter}")

            chapter_result = await self.write_chapter(
                chapter_number=chapter_number,
                word_budget=word_budget_per_chapter,
                context=context
            )

            results["chapters"].append(chapter_result)

            if chapter_result.get("success"):
                results["completed_chapters"] += 1
            else:
                results["failed_chapters"].append({
                    "chapter_number": chapter_number,
                    "error": chapter_result.get("error")
                })

            # 回调
            if on_chapter_complete:
                try:
                    if asyncio.iscoroutinefunction(on_chapter_complete):
                        await on_chapter_complete(chapter_number, chapter_result)
                    else:
                        on_chapter_complete(chapter_number, chapter_result)
                except Exception as e:
                    logger.error(f"Callback error: {e}")

        results["completed_at"] = datetime.now().isoformat()
        results["success_rate"] = results["completed_chapters"] / results["total_chapters"]

        return results

    def get_progress(self, chapter_number: int) -> Optional[WorkflowProgress]:
        """获取章节进度"""
        return self._progress.get(chapter_number)

    def get_all_progress(self) -> Dict[int, WorkflowProgress]:
        """获取所有进度"""
        return self._progress


class WorkflowMonitor:
    """工作流监控器"""

    def __init__(self):
        self._workflows: Dict[str, WorkflowOrchestrator] = {}
        self._metrics: Dict[str, List[Dict]] = {}

    def register(self, novel_id: str, orchestrator: WorkflowOrchestrator):
        """注册工作流"""
        self._workflows[novel_id] = orchestrator

        # 注册回调收集指标
        orchestrator.on("on_stage_complete", lambda p, s, r: self._record_metric(p, s, "complete"))
        orchestrator.on("on_error", lambda p, s, e: self._record_metric(p, s, "error"))

    def _record_metric(self, progress: WorkflowProgress, stage: WorkflowStage, event_type: str):
        """记录指标"""
        if progress.novel_id not in self._metrics:
            self._metrics[progress.novel_id] = []

        self._metrics[progress.novel_id].append({
            "chapter": progress.chapter_number,
            "stage": stage.value,
            "event": event_type,
            "timestamp": datetime.now().isoformat(),
            "duration": progress.duration_seconds
        })

    def get_metrics(self, novel_id: str) -> List[Dict]:
        """获取指标"""
        return self._metrics.get(novel_id, [])

    def get_summary(self, novel_id: str) -> Dict[str, Any]:
        """获取汇总统计"""
        metrics = self.get_metrics(novel_id)
        if not metrics:
            return {}

        stages = {}
        for m in metrics:
            stage = m["stage"]
            if stage not in stages:
                stages[stage] = {"count": 0, "errors": 0, "total_duration": 0}

            stages[stage]["count"] += 1
            if m["event"] == "error":
                stages[stage]["errors"] += 1
            stages[stage]["total_duration"] += m.get("duration", 0)

        return {
            "total_events": len(metrics),
            "stages": stages,
            "error_rate": sum(1 for m in metrics if m["event"] == "error") / len(metrics)
        }


# 全局监控器实例
workflow_monitor = WorkflowMonitor()


async def create_orchestrator(
    db: Session,
    novel_id: str,
    config: Optional[WorkflowConfig] = None
) -> WorkflowOrchestrator:
    """创建并注册工作流编排器"""
    orchestrator = WorkflowOrchestrator(db, novel_id, config)
    workflow_monitor.register(novel_id, orchestrator)
    return orchestrator