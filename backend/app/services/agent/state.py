"""
Novel Writing State - Extended for Five-Stage Chapter Loop

支持五段式闭环：Preflight → Beat → Write → Review → Postmortem
"""

import operator
from typing import Annotated, List, TypedDict, Union, Optional, Dict, Any
from langchain_core.messages import BaseMessage


class BeatSheetItem(TypedDict):
    """Beat Sheet 场景项"""
    beat_id: str              # 场景ID
    title: str                # 场景标题
    action: str               # 核心动作/事件
    characters: List[str]     # 出场人物
    conflict: Optional[str]   # 冲突点
    emotion_beat: Optional[str]  # 情绪节拍
    foreshadow_action: Optional[str]  # 伏笔动作: create/strengthen/payoff
    foreshadow_id: Optional[str]      # 关联的伏笔ID
    target_words: int         # 目标字数
    status: str               # pending/writing/completed


class QAReport(TypedDict):
    """QA 评分报告"""
    word_count_achieved: bool     # 字数是否达标
    consistency_score: float      # 一致性评分 (0-5)
    character_consistency: float  # 人设一致性
    plot_coherence: float         # 剧情连贯性
    foreshadow_handled: bool      # 伏笔处理情况
    issues: List[str]             # 问题列表
    suggestions: List[str]        # 改进建议


class NovelWritingState(TypedDict):
    """
    小说写作工作流的共享状态（扩展版）

    支持五段式章节循环
    """
    # =========================================================================
    # 基础字段
    # =========================================================================

    # 消息历史，追加模式
    messages: Annotated[List[BaseMessage], operator.add]

    # 用户输入/初始灵感
    user_prompt: str

    # =========================================================================
    # 核心产出物
    # =========================================================================

    # 大纲
    outline: Optional[str]

    # 章节内容
    chapter_content: Optional[str]

    # 审核意见
    critique: Optional[str]

    # =========================================================================
    # 流程控制
    # =========================================================================

    # 修改轮次
    revision_count: int

    # 下一步动作 (approve, revise, abort)
    next_action: Optional[str]

    # 下一步调用的节点名称
    next_node: Optional[str]

    # 当前阶段 (preflight/planning/writing/reviewing/editing/postmortem)
    current_stage: Optional[str]

    # =========================================================================
    # 上下文信息
    # =========================================================================

    # 任务ID (Agent Task UUID)
    task_id: Optional[str]

    # 小说ID
    novel_id: Optional[str]

    # 章节ID
    chapter_id: Optional[str]

    # 章节号
    chapter_number: Optional[int]

    # LLM 配置
    llm_config: Optional[dict]

    # =========================================================================
    # Preflight 阶段产出
    # =========================================================================

    # 写前约束包
    context_bundle: Optional[Dict[str, Any]]

    # Canon 设定
    canon_data: Optional[Dict[str, Any]]

    # 未回收伏笔列表
    open_plot_threads: Optional[List[Dict[str, Any]]]

    # 前 N 章摘要
    previous_chapters_summary: Optional[List[Dict[str, Any]]]

    # 风格卡
    style_card: Optional[Dict[str, Any]]

    # =========================================================================
    # Planning (Beat Sheet) 阶段产出
    # =========================================================================

    # Beat Sheet 列表
    beat_sheet: Optional[List[BeatSheetItem]]

    # 总目标字数
    target_word_count: Optional[int]

    # 当前 Beat 索引
    current_beat_index: Optional[int]

    # 伏笔动作清单
    foreshadow_actions: Optional[List[Dict[str, Any]]]

    # =========================================================================
    # Writing 阶段产出
    # =========================================================================

    # 已完成的场景内容
    completed_beats: Optional[List[Dict[str, Any]]]

    # 累计字数
    accumulated_words: Optional[int]

    # 写作中发现的吃书点
    consistency_warnings: Optional[List[str]]

    # =========================================================================
    # Review 阶段产出
    # =========================================================================

    # QA 评分报告
    qa_report: Optional[QAReport]

    # 伏笔状态变更建议
    foreshadow_status_updates: Optional[List[Dict[str, Any]]]

    # 是否需要重写
    needs_rewrite: Optional[bool]

    # =========================================================================
    # Postmortem 阶段产出
    # =========================================================================

    # Canon 差异
    canon_diff: Optional[List[Dict[str, Any]]]

    # 章节复盘数据
    postmortem_data: Optional[Dict[str, Any]]

    # 沉淀的技巧
    mined_techniques: Optional[List[Dict[str, Any]]]

    # 沉淀的素材
    mined_materials: Optional[List[Dict[str, Any]]]


# =========================================================================
# 辅助函数
# =========================================================================

def create_initial_state(
    user_prompt: str,
    novel_id: Optional[str] = None,
    chapter_id: Optional[str] = None,
    chapter_number: Optional[int] = None,
    target_word_count: Optional[int] = None,
    task_id: Optional[str] = None
) -> NovelWritingState:
    """
    创建初始状态

    Args:
        user_prompt: 用户输入
        novel_id: 小说ID
        chapter_id: 章节ID
        chapter_number: 章节号
        target_word_count: 目标字数
        task_id: 任务ID (Agent Task UUID)

    Returns:
        初始化的状态字典
    """
    return NovelWritingState(
        messages=[],
        user_prompt=user_prompt,
        outline=None,
        chapter_content=None,
        critique=None,
        revision_count=0,
        next_action=None,
        next_node=None,
        current_stage="preflight",
        task_id=task_id,
        novel_id=novel_id,
        chapter_id=chapter_id,
        chapter_number=chapter_number,
        llm_config=None,
        context_bundle=None,
        canon_data=None,
        open_plot_threads=None,
        previous_chapters_summary=None,
        style_card=None,
        beat_sheet=None,
        target_word_count=target_word_count,
        current_beat_index=0,
        foreshadow_actions=None,
        completed_beats=None,
        accumulated_words=0,
        consistency_warnings=None,
        qa_report=None,
        foreshadow_status_updates=None,
        needs_rewrite=False,
        canon_diff=None,
        postmortem_data=None,
        mined_techniques=None,
        mined_materials=None
    )


def update_state_field(
    state: NovelWritingState,
    field: str,
    value: Any
) -> NovelWritingState:
    """
    更新状态的某个字段

    Args:
        state: 当前状态
        field: 字段名
        value: 新值

    Returns:
        更新后的状态
    """
    new_state = dict(state)
    new_state[field] = value
    return NovelWritingState(**new_state)