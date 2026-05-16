"""
Word Count Enforcer - 字数硬约束执行器

核心原则：字数只能多不能少

功能：
1. 在章节保存前强制检查字数
2. 字数不足时返回错误，要求智能体补写
3. 提供补写指导
"""

import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from app.services.word_count import WordCountService, WordCountConfig

logger = logging.getLogger(__name__)


@dataclass
class WordCountCheckResult:
    """字数检查结果"""
    passed: bool
    actual_words: int
    target_words: int
    deficit: int
    message: str
    expansion_guidance: Optional[str] = None
    expansion_strategies: Optional[List[Dict[str, Any]]] = None


class WordCountEnforcer:
    """
    字数硬约束执行器

    在章节创建/更新时强制检查字数，确保达标
    """

    def __init__(
        self,
        min_word_count: int = 2000,
        tolerance: int = 100,
        max_retry_hints: int = 3
    ):
        self.min_word_count = min_word_count
        self.tolerance = tolerance
        self.max_retry_hints = max_retry_hints
        self.word_count_service = WordCountService(WordCountConfig())

    def check_chapter_content(
        self,
        content: str,
        target_word_count: Optional[int] = None
    ) -> WordCountCheckResult:
        """
        检查章节内容字数

        Args:
            content: 章节内容
            target_word_count: 目标字数（可选，默认使用 min_word_count）

        Returns:
            WordCountCheckResult: 检查结果
        """
        target = target_word_count or self.min_word_count
        actual = self.word_count_service.count_words(content)
        deficit = target - actual

        # 检查是否达标（允许容忍度）
        passed = actual >= (target - self.tolerance)

        if passed:
            return WordCountCheckResult(
                passed=True,
                actual_words=actual,
                target_words=target,
                deficit=max(0, deficit),
                message=f"字数达标: {actual}/{target}字"
            )
        else:
            # 生成补写指导
            strategies = self.word_count_service.generate_expansion_strategy(deficit)
            guidance = self._generate_expansion_guidance(deficit, strategies)

            return WordCountCheckResult(
                passed=False,
                actual_words=actual,
                target_words=target,
                deficit=deficit,
                message=f"字数不足: {actual}/{target}字，差{deficit}字",
                expansion_guidance=guidance,
                expansion_strategies=strategies
            )

    def _generate_expansion_guidance(
        self,
        deficit: int,
        strategies: List[Dict[str, Any]]
    ) -> str:
        """生成补写指导"""
        guidance_parts = [
            f"【字数硬约束提醒】",
            f"当前内容字数不足，需要补充约 {deficit} 字。",
            f"",
            f"请按以下优先级进行扩写：",
            f""
        ]

        for strategy in strategies:
            priority = strategy.get("priority_order", "?")
            description = strategy.get("description", "")
            target = strategy.get("target_words", 0)
            examples = strategy.get("examples", [])

            guidance_parts.append(f"### 优先级{priority}: {description}")
            guidance_parts.append(f"目标补充: {target}字")
            if examples:
                guidance_parts.append("扩写示例:")
                for ex in examples[:2]:
                    guidance_parts.append(f"  - {ex}")
            guidance_parts.append("")

        guidance_parts.extend([
            "【扩写技巧】",
            "1. 增加环境描写：光影、声音、气味、温度",
            "2. 增加人物细节：表情、动作、心理活动",
            "3. 增加对话细节：语气、停顿、潜台词",
            "4. 增加冲突层次：观点对立、利益冲突、情感纠葛",
            "",
            "请继续扩写内容，直到字数达标。"
        ])

        return "\n".join(guidance_parts)

    def get_min_word_count_for_chapter(
        self,
        chapter_number: int,
        novel_type: Optional[str] = None
    ) -> int:
        """
        获取章节最小字数

        可根据章节类型、小说类型动态调整
        """
        base = self.min_word_count

        # 高潮章节可以要求更多
        # if is_climax_chapter:
        #     return int(base * 1.2)

        return base


# 全局实例
_word_count_enforcer: Optional[WordCountEnforcer] = None


def get_word_count_enforcer(
    min_word_count: int = 2000,
    tolerance: int = 100
) -> WordCountEnforcer:
    """获取字数约束执行器实例"""
    global _word_count_enforcer
    if _word_count_enforcer is None:
        _word_count_enforcer = WordCountEnforcer(
            min_word_count=min_word_count,
            tolerance=tolerance
        )
    return _word_count_enforcer