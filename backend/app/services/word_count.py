"""
Word Count Constraint Service - 字数硬约束系统

原则：字数只能多不能少

实现：
1. Beat 级字数预算分配
2. 场景字数实时累计检查
3. QA Gate 字数验证
4. 自动补写模式
5. 补写优先策略
"""

import logging
import re
from typing import Optional, List, Dict, Any, Tuple
from enum import Enum

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class ExpansionPriority(str, Enum):
    """扩写优先级"""
    CONFLICT = "conflict"           # 补冲突 (最高优先级)
    COST = "cost"                   # 补代价
    INFORMATION = "information"     # 补信息增量
    DETAIL = "detail"               # 补具象细节 (最低优先级)


class WordCountConfig:
    """字数约束配置"""

    # 字数偏差容忍量
    TOLERANCE: int = 100

    # 补写最大迭代次数
    MAX_ITERATIONS: int = 3

    # 差距 < 10% 直接接受
    ACCEPT_THRESHOLD: float = 0.1

    # 每 Beat 最小字数
    MIN_BEAT_WORDS: int = 300

    # 每 Beat 最大字数（避免过长）
    MAX_BEAT_WORDS: int = 1000


class WordCountService:
    """
    字数约束服务

    提供字数分配、检查、补写建议等核心功能
    """

    def __init__(self, config: Optional[WordCountConfig] = None):
        self.config = config or WordCountConfig()

    # =========================================================================
    # 字数分配
    # =========================================================================

    def allocate_word_budget(
        self,
        total_target: int,
        num_beats: int,
        beat_weights: Optional[List[float]] = None
    ) -> List[int]:
        """
        分配字数预算到各个 Beat

        Args:
            total_target: 总目标字数
            num_beats: 场景数量
            beat_weights: 各场景权重（可选）

        Returns:
            各场景的字数预算列表
        """
        # 默认权重：按情绪节拍分配
        # setup < rising < tension < climax < falling
        if beat_weights is None:
            if num_beats <= 4:
                beat_weights = [0.2, 0.25, 0.35, 0.2]
            elif num_beats <= 6:
                beat_weights = [0.15, 0.18, 0.20, 0.22, 0.15, 0.10]
            else:
                # 扩展到更多场景
                beat_weights = [0.12, 0.14, 0.14, 0.16, 0.18, 0.14, 0.12]

        # 调整权重数量
        if len(beat_weights) < num_beats:
            # 扩展权重
            beat_weights = beat_weights + [0.1] * (num_beats - len(beat_weights))
        elif len(beat_weights) > num_beats:
            # 截断权重
            beat_weights = beat_weights[:num_beats]

        # 归一化权重
        total_weight = sum(beat_weights)
        beat_weights = [w / total_weight for w in beat_weights]

        # 计算字数预算
        budgets = []
        remaining = total_target

        for i, weight in enumerate(beat_weights):
            if i == num_beats - 1:
                # 最后一个场景获得剩余所有字数
                budget = remaining
            else:
                budget = int(total_target * weight)
                remaining -= budget

            # 确保在合理范围内
            budget = max(self.config.MIN_BEAT_WORDS, budget)
            budget = min(self.config.MAX_BEAT_WORDS, budget)
            budgets.append(budget)

        return budgets

    def validate_beat_allocation(
        self,
        beat_budgets: List[int],
        target_word_count: int
    ) -> Tuple[bool, str]:
        """
        验证 Beat 字数分配是否合理

        Args:
            beat_budgets: 各场景字数预算
            target_word_count: 目标字数

        Returns:
            (是否有效, 消息)
        """
        total_allocated = sum(beat_budgets)

        if total_allocated < target_word_count:
            return False, f"字数分配不足: {total_allocated} < {target_word_count}"

        if total_allocated > target_word_count * 1.2:
            return False, f"字数分配过多: {total_allocated} > {target_word_count * 1.2}"

        # 检查每个 Beat 的字数是否合理
        for i, budget in enumerate(beat_budgets):
            if budget < self.config.MIN_BEAT_WORDS:
                return False, f"场景 {i+1} 字数过少: {budget} < {self.config.MIN_BEAT_WORDS}"

        return True, f"字数分配有效: 总计 {total_allocated} 字"

    # =========================================================================
    # 字数检查
    # =========================================================================

    def count_words(self, content: str) -> int:
        """
        统计字数

        中文字符按 1 字计算，英文按单词计算
        """
        if not content:
            return 0

        # 移除空白字符
        content = content.strip()

        # 简化统计：直接计算字符数（中文场景为主）
        # 排除空格和换行
        count = len(re.sub(r'\s', '', content))

        return count

    def check_word_count(
        self,
        actual: int,
        target: int
    ) -> Dict[str, Any]:
        """
        检查字数是否达标

        Args:
            actual: 实际字数
            target: 目标字数

        Returns:
            检查结果
        """
        deficit = target - actual
        ratio = actual / target if target > 0 else 0

        result = {
            "actual": actual,
            "target": target,
            "deficit": deficit,
            "ratio": ratio,
            "achieved": actual >= target - self.config.TOLERANCE,
            "status": "unknown"
        }

        if actual >= target:
            result["status"] = "exceeded"
        elif actual >= target - self.config.TOLERANCE:
            result["status"] = "achieved"
        elif ratio >= 1 - self.config.ACCEPT_THRESHOLD:
            result["status"] = "acceptable"
        else:
            result["status"] = "insufficient"

        return result

    def check_beat_word_counts(
        self,
        beat_sheet: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        检查所有 Beat 的字数

        Args:
            beat_sheet: Beat Sheet 列表

        Returns:
            检查结果汇总
        """
        results = {
            "total_actual": 0,
            "total_target": 0,
            "beats": [],
            "insufficient_beats": [],
            "all_achieved": True
        }

        for beat in beat_sheet:
            target = beat.get("target_words", 0)
            content = beat.get("content", "")
            actual = self.count_words(content)

            check_result = self.check_word_count(actual, target)
            check_result["beat_id"] = beat.get("beat_id")
            check_result["beat_index"] = beat.get("beat_index")

            results["beats"].append(check_result)
            results["total_actual"] += actual
            results["total_target"] += target

            if check_result["status"] == "insufficient":
                results["insufficient_beats"].append(check_result)
                results["all_achieved"] = False

        return results

    # =========================================================================
    # 补写策略
    # =========================================================================

    def generate_expansion_strategy(
        self,
        deficit: int,
        beat_context: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        生成扩写策略

        按优先级返回扩写建议

        Args:
            deficit: 缺少的字数
            beat_context: 场景上下文

        Returns:
            扩写策略列表
        """
        strategies = []

        # 计算每个优先级需要补充的字数
        # 按 4:3:2:1 的比例分配
        priority_ratios = {
            ExpansionPriority.CONFLICT: 0.4,
            ExpansionPriority.COST: 0.3,
            ExpansionPriority.INFORMATION: 0.2,
            ExpansionPriority.DETAIL: 0.1
        }

        for priority, ratio in priority_ratios.items():
            words_needed = int(deficit * ratio)
            if words_needed > 0:
                strategies.append({
                    "priority": priority.value,
                    "priority_order": list(ExpansionPriority).index(priority) + 1,
                    "target_words": words_needed,
                    "description": self._get_priority_description(priority),
                    "examples": self._get_priority_examples(priority, beat_context)
                })

        return strategies

    def _get_priority_description(self, priority: ExpansionPriority) -> str:
        """获取优先级描述"""
        descriptions = {
            ExpansionPriority.CONFLICT: "增加场景冲突：在对话中加入观点对立、外部干扰、意外转折",
            ExpansionPriority.COST: "增加角色代价：描述角色在行动中的心理挣扎、实际损失、牺牲",
            ExpansionPriority.INFORMATION: "推进主线或揭露细节：透露更多伏笔线索、世界观信息",
            ExpansionPriority.DETAIL: "增加感官细节：环境描写、微动作、感官体验（视觉/听觉/触觉/嗅觉）"
        }
        return descriptions.get(priority, "")

    def _get_priority_examples(
        self,
        priority: ExpansionPriority,
        context: Optional[Dict[str, Any]]
    ) -> List[str]:
        """获取优先级示例"""
        examples = {
            ExpansionPriority.CONFLICT: [
                "「你疯了吗？」他猛地站起身，椅子在地上划出刺耳的声响。",
                "两人对视，空气中仿佛有火花迸溅。",
                "「这不是我想要的。」她摇了摇头，语气中带着不容置疑的坚定。"
            ],
            ExpansionPriority.COST: [
                "这个决定意味着他将失去多年经营的一切。",
                "她的手在颤抖，不是因为恐惧，而是因为即将付出的代价太过沉重。",
                "选择从来都不是免费的，他知道这一点。"
            ],
            ExpansionPriority.INFORMATION: [
                "那块玉佩在月光下泛着奇异的光芒，似乎隐藏着某种古老的秘密。",
                "老人的话语中带着深意：「真相往往比谎言更难以接受。」",
                "这一切，都与那个预言有关。"
            ],
            ExpansionPriority.DETAIL: [
                "窗外的梧桐叶在风中沙沙作响，投下斑驳的影子。",
                "空气中弥漫着淡淡的茶香，混合着书页的墨味。",
                "她的眼眸如同深秋的湖水，平静中透着说不清的情绪。"
            ]
        }
        return examples.get(priority, [])

    def get_expansion_prompt(
        self,
        deficit: int,
        current_content: str,
        beat_context: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        生成扩写 Prompt

        Args:
            deficit: 缺少的字数
            current_content: 当前内容
            beat_context: 场景上下文

        Returns:
            扩写提示
        """
        strategies = self.generate_expansion_strategy(deficit, beat_context)

        prompt_parts = [
            f"当前内容字数不足，需要扩写约 {deficit} 字。",
            "",
            "请按以下优先级进行扩写：",
            ""
        ]

        for strategy in strategies:
            prompt_parts.append(f"### 优先级 {strategy['priority_order']}: {strategy['description']}")
            prompt_parts.append(f"目标补充字数: {strategy['target_words']} 字")
            prompt_parts.append("示例:")
            for example in strategy["examples"][:2]:
                prompt_parts.append(f"  - {example}")
            prompt_parts.append("")

        prompt_parts.extend([
            "注意事项:",
            "1. 扩写内容需与现有情节自然衔接",
            "2. 避免单纯堆砌描写，要有实质内容",
            "3. 保持人物性格和场景氛围的一致性"
        ])

        return "\n".join(prompt_parts)

    # =========================================================================
    # 补写迭代
    # =========================================================================

    def should_continue_expansion(
        self,
        iteration: int,
        current_words: int,
        target_words: int
    ) -> Tuple[bool, str]:
        """
        判断是否需要继续补写

        Args:
            iteration: 当前迭代次数
            current_words: 当前字数
            target_words: 目标字数

        Returns:
            (是否继续, 原因)
        """
        if current_words >= target_words - self.config.TOLERANCE:
            return False, "字数已达标"

        if iteration >= self.config.MAX_ITERATIONS:
            return False, f"已达到最大迭代次数 {self.config.MAX_ITERATIONS}"

        deficit_ratio = (target_words - current_words) / target_words
        if deficit_ratio <= self.config.ACCEPT_THRESHOLD:
            return False, f"差距在可接受范围内 ({deficit_ratio:.1%})"

        return True, f"字数不足，需要继续补写 (差 {target_words - current_words} 字)"

    def calculate_expansion_needed(
        self,
        current_words: int,
        target_words: int
    ) -> int:
        """
        计算需要扩写的字数

        Args:
            current_words: 当前字数
            target_words: 目标字数

        Returns:
            需要扩写的字数
        """
        deficit = target_words - current_words

        # 增加一些缓冲，避免多次迭代
        buffer = max(50, int(deficit * 0.1))

        return deficit + buffer


class WordCountValidator:
    """
    字数验证器

    用于各阶段的字数检查和验证
    """

    def __init__(self, service: Optional[WordCountService] = None):
        self.service = service or WordCountService()

    def validate_chapter(
        self,
        content: str,
        target_word_count: int
    ) -> Dict[str, Any]:
        """
        验证章节字数

        Args:
            content: 章节内容
            target_word_count: 目标字数

        Returns:
            验证结果
        """
        actual_words = self.service.count_words(content)
        check_result = self.service.check_word_count(actual_words, target_word_count)

        result = {
            "valid": check_result["achieved"],
            "actual_words": actual_words,
            "target_words": target_word_count,
            "deficit": check_result["deficit"],
            "status": check_result["status"],
            "message": ""
        }

        if check_result["achieved"]:
            result["message"] = f"字数达标: {actual_words}/{target_word_count}"
        else:
            result["message"] = f"字数不足: {actual_words}/{target_word_count}, 差 {check_result['deficit']} 字"

        return result

    def validate_beat_sheet(
        self,
        beat_sheet: List[Dict[str, Any]],
        target_word_count: int
    ) -> Dict[str, Any]:
        """
        验证 Beat Sheet 字数分配

        Args:
            beat_sheet: Beat Sheet
            target_word_count: 目标字数

        Returns:
            验证结果
        """
        budgets = [beat.get("target_words", 0) for beat in beat_sheet]
        is_valid, message = self.service.validate_beat_allocation(budgets, target_word_count)

        return {
            "valid": is_valid,
            "message": message,
            "total_budget": sum(budgets),
            "beat_count": len(beat_sheet)
        }

    def get_retry_info(
        self,
        content: str,
        target_word_count: int,
        iteration: int
    ) -> Dict[str, Any]:
        """
        获取重试信息

        Args:
            content: 当前内容
            target_word_count: 目标字数
            iteration: 当前迭代次数

        Returns:
            重试信息
        """
        actual_words = self.service.count_words(content)
        should_continue, reason = self.service.should_continue_expansion(
            iteration, actual_words, target_word_count
        )

        result = {
            "iteration": iteration,
            "should_continue": should_continue,
            "reason": reason,
            "actual_words": actual_words,
            "target_words": target_word_count
        }

        if should_continue:
            result["expansion_needed"] = self.service.calculate_expansion_needed(
                actual_words, target_word_count
            )
            result["expansion_prompt"] = self.service.get_expansion_prompt(
                target_word_count - actual_words, content
            )

        return result


# =============================================================================
# 扩写和精简工具的实现逻辑
# =============================================================================

async def expand_content(
    content: str,
    target_words: int,
    context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    扩写内容

    Args:
        content: 当前内容
        target_words: 目标字数
        context: 上下文

    Returns:
        扩写结果
    """
    service = WordCountService()

    current_words = service.count_words(content)
    deficit = target_words - current_words

    if deficit <= 0:
        return {
            "success": True,
            "message": "字数已达标，无需扩写",
            "current_words": current_words,
            "target_words": target_words
        }

    strategies = service.generate_expansion_strategy(deficit, context)

    return {
        "success": True,
        "message": f"需要扩写 {deficit} 字",
        "current_words": current_words,
        "target_words": target_words,
        "deficit": deficit,
        "strategies": strategies,
        "expansion_prompt": service.get_expansion_prompt(deficit, content, context)
    }


async def condense_content(
    content: str,
    target_words: int,
    preserve_key_points: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    精简内容

    Args:
        content: 当前内容
        target_words: 目标字数
        preserve_key_points: 需要保留的关键点

    Returns:
        精简结果
    """
    service = WordCountService()

    current_words = service.count_words(content)
    excess = current_words - target_words

    if excess <= 0:
        return {
            "success": True,
            "message": "字数已在目标范围内",
            "current_words": current_words,
            "target_words": target_words
        }

    # 精简策略
    condense_strategies = [
        {
            "priority": 1,
            "action": "删除重复内容",
            "description": "检查是否有重复的观点或描写，删除冗余部分"
        },
        {
            "priority": 2,
            "action": "压缩过渡段落",
            "description": "缩短场景之间的过渡描写，保留核心情节"
        },
        {
            "priority": 3,
            "action": "精简修饰语",
            "description": "删除不必要的形容词和副词，保留关键修饰"
        },
        {
            "priority": 4,
            "action": "合并相似内容",
            "description": "将表达相似意思的句子合并"
        }
    ]

    return {
        "success": True,
        "message": f"需要精简 {excess} 字",
        "current_words": current_words,
        "target_words": target_words,
        "excess": excess,
        "strategies": condense_strategies,
        "preserve_key_points": preserve_key_points or []
    }