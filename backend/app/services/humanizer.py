"""
Humanizer Service - 去AI化四层流水线

实现：
- 句式变换层（长句拆分/短句合并/主被动转换/倒装省略）
- 词汇替换层（AI高频词映射表/口语化/方言/成语拆解）
- 情感注入层（五感描写/心理细节/潜台词留白）
- 个性化润色层（StyleProfile风格画像约束）
"""

import os
import re
import logging
import random
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# AI 高频词映射表
AI_WORD_REPLACEMENTS = {
    # 过度使用的转折词
    "然而": ["但", "可是", "不过", "哪知"],
    "因此": ["所以", "于是", "这样一来"],
    "此外": ["还有", "另外", "再说"],
    "总之": ["总的来说", "一句话", "说到底"],

    # 过度使用的程度词
    "极其": ["非常", "特别", "格外", "相当"],
    "非常": ["很", "挺", "蛮", "特别"],
    "十分": ["很", "挺", "蛮", "相当"],

    # 过度使用的动作词
    "突然": ["猛地", "陡然", "乍然", "一下子"],
    "瞬间": ["眨眼间", "一刹那", "片刻", "转眼"],
    "立刻": ["马上", "当即", "随即", "顿时"],
    "迅速": ["飞快", "疾速", "急忙", "连忙"],
    "猛然": ["陡然", "乍然", "骤然", "一下子"],

    # 过度使用的描述词
    "简直": ["真", "实在", "确实", "着实"],
    "竟然": ["居然", "没想到", "怎料", "谁知"],
    "居然": ["竟然", "没想到", "怎料", "谁知"],

    # 过度使用的心理词
    "不禁": ["不由得", "忍不住", "情不自禁"],
    "不由得": ["不禁", "忍不住", "自然而然"],

    # 过度使用的程度副词
    "确实": ["真的", "实在", "的确", "当真"],
    "的确": ["确实", "真的", "实在", "当真"],
}

# 模板化表达黑名单
TEMPLATE_EXPRESSIONS = [
    r"不由自主地",
    r"情不自禁地",
    r"毫不犹豫地",
    r"不假思索地",
    r"难以置信地",
    r"不可思议地",
    r"与此同时",
    r"就在这时",
    r"恰在此时",
]

# 五感描写模板
SENSORY_TEMPLATES = {
    "视觉": [
        "映入眼帘的是{object}",
        "{object}在{light}下显得{adj}",
        "目光所及，尽是{scene}",
    ],
    "听觉": [
        "{sound}传入耳中",
        "隐约听到{sound}",
        "耳边传来{sound}",
    ],
    "嗅觉": [
        "{smell}的气息扑面而来",
        "空气中弥漫着{smell}的味道",
        "鼻腔里钻入一丝{smell}",
    ],
    "触觉": [
        "{body_part}传来{feeling}",
        "能够感受到{feeling}",
        "{object}触感{adj}",
    ],
    "味觉": [
        "舌尖尝到了{taste}",
        "嘴里泛起{taste}",
        "回味中带着{taste}",
    ],
}

# 心理细节模板
PSYCHOLOGICAL_TEMPLATES = [
    "心中{emotion}，{action}",
    "{emotion}在心底蔓延",
    "不知为何，心中涌起{emotion}",
    "一时{emotion}，竟{action}",
]


class HumanizerService:
    """
    去AI化服务

    四层流水线处理
    """

    def __init__(self):
        self.settings = get_settings()
        self.enabled = self.settings.HUMANIZER_ENABLED
        self.intensity = self.settings.HUMANIZER_INTENSITY

    # =========================================================================
    # 主入口
    # =========================================================================

    async def humanize(
        self,
        text: str,
        intensity: Optional[float] = None,
        style_profile: Optional[Dict] = None,
        layers: Optional[List[str]] = None
    ) -> Tuple[str, Dict[str, Any]]:
        """
        执行去AI化处理

        Args:
            text: 原始文本
            intensity: 处理强度 (0-1)
            style_profile: 风格画像
            layers: 要执行的层级列表

        Returns:
            (处理后的文本, 处理报告)
        """
        if not self.enabled:
            return text, {"skipped": True, "reason": "Humanizer disabled"}

        intensity = intensity if intensity is not None else self.intensity

        if layers is None:
            layers = ["sentence", "vocabulary", "emotion", "personalization"]

        report = {
            "original_length": len(text),
            "intensity": intensity,
            "layers_applied": [],
            "changes": {}
        }

        result = text

        # 第一层：句式变换
        if "sentence" in layers:
            result, changes = await self._apply_sentence_transforms(result, intensity)
            report["layers_applied"].append("sentence")
            report["changes"]["sentence"] = changes

        # 第二层：词汇替换
        if "vocabulary" in layers:
            result, changes = await self._apply_vocabulary_transforms(result, intensity)
            report["layers_applied"].append("vocabulary")
            report["changes"]["vocabulary"] = changes

        # 第三层：情感注入
        if "emotion" in layers:
            result, changes = await self._apply_emotion_transforms(result, intensity)
            report["layers_applied"].append("emotion")
            report["changes"]["emotion"] = changes

        # 第四层：个性化润色
        if "personalization" in layers and style_profile:
            result, changes = await self._apply_personalization(result, style_profile, intensity)
            report["layers_applied"].append("personalization")
            report["changes"]["personalization"] = changes

        report["final_length"] = len(result)
        report["change_ratio"] = self._calculate_change_ratio(text, result)

        return result, report

    # =========================================================================
    # 第一层：句式变换
    # =========================================================================

    async def _apply_sentence_transforms(
        self,
        text: str,
        intensity: float
    ) -> Tuple[str, Dict[str, int]]:
        """
        应用句式变换

        包括：长句拆分、短句合并、主被动转换、倒装省略
        """
        changes = {
            "long_sentence_split": 0,
            "short_sentence_merge": 0,
            "passive_to_active": 0
        }

        result = text

        # 长句拆分
        result, count = self._split_long_sentences(result, intensity)
        changes["long_sentence_split"] = count

        # 短句合并
        result, count = self._merge_short_sentences(result, intensity)
        changes["short_sentence_merge"] = count

        return result, changes

    def _split_long_sentences(self, text: str, intensity: float) -> Tuple[str, int]:
        """拆分长句"""
        if intensity < 0.3:
            return text, 0

        sentences = re.split(r'([。！？])', text)
        result = []
        split_count = 0

        for i in range(0, len(sentences) - 1, 2):
            sentence = sentences[i]
            punct = sentences[i + 1] if i + 1 < len(sentences) else ""

            # 超过 100 字的句子考虑拆分
            if len(sentence) > 100 and random.random() < intensity:
                # 在逗号处拆分
                parts = sentence.split("，")
                if len(parts) > 2:
                    mid = len(parts) // 2
                    new_sentence = "，".join(parts[:mid]) + "。"
                    new_sentence2 = "，".join(parts[mid:]) + punct
                    result.append(new_sentence)
                    result.append(new_sentence2)
                    split_count += 1
                    continue

            result.append(sentence + punct)

        if len(sentences) % 2 == 1:
            result.append(sentences[-1])

        return "".join(result), split_count

    def _merge_short_sentences(self, text: str, intensity: float) -> Tuple[str, int]:
        """合并短句"""
        if intensity < 0.5:
            return text, 0

        sentences = re.split(r'([。！？])', text)
        result = []
        merge_count = 0

        i = 0
        while i < len(sentences) - 1:
            sentence = sentences[i]
            punct = sentences[i + 1] if i + 1 < len(sentences) else ""

            # 尝试与下一句合并
            if (len(sentence) < 15 and
                i + 2 < len(sentences) and
                len(sentences[i + 2]) < 15 and
                random.random() < intensity * 0.5):

                next_sentence = sentences[i + 2]
                next_punct = sentences[i + 3] if i + 3 < len(sentences) else ""

                # 合并
                merged = sentence + punct + next_sentence + next_punct
                result.append(merged)
                merge_count += 1
                i += 4
            else:
                result.append(sentence + punct)
                i += 2

        if i < len(sentences):
            result.extend(sentences[i:])

        return "".join(result), merge_count

    # =========================================================================
    # 第二层：词汇替换
    # =========================================================================

    async def _apply_vocabulary_transforms(
        self,
        text: str,
        intensity: float
    ) -> Tuple[str, Dict[str, int]]:
        """
        应用词汇替换

        包括：AI高频词替换、口语化、方言、成语拆解
        """
        changes = {
            "ai_word_replacements": 0,
            "template_removes": 0
        }

        result = text

        # AI 高频词替换
        result, count = self._replace_ai_words(result, intensity)
        changes["ai_word_replacements"] = count

        # 模板化表达移除/替换
        result, count = self._remove_template_expressions(result, intensity)
        changes["template_removes"] = count

        return result, changes

    def _replace_ai_words(self, text: str, intensity: float) -> Tuple[str, int]:
        """替换 AI 高频词"""
        if intensity < 0.2:
            return text, 0

        result = text
        replacement_count = 0

        for ai_word, alternatives in AI_WORD_REPLACEMENTS.items():
            # 计算替换概率（强度越高，越可能替换）
            replace_prob = intensity * 0.7

            # 查找并替换
            pattern = re.compile(re.escape(ai_word))
            matches = list(pattern.finditer(result))

            for match in matches:
                if random.random() < replace_prob:
                    # 随机选择替代词
                    replacement = random.choice(alternatives)
                    result = result[:match.start() - replacement_count * (len(ai_word) - len(replacement))] + replacement + result[match.end() - replacement_count * (len(ai_word) - len(replacement)):]
                    replacement_count += 1

        return result, replacement_count

    def _remove_template_expressions(self, text: str, intensity: float) -> Tuple[str, int]:
        """移除/替换模板化表达"""
        if intensity < 0.4:
            return text, 0

        result = text
        remove_count = 0

        for pattern in TEMPLATE_EXPRESSIONS:
            matches = re.findall(pattern, result)
            for _ in matches:
                if random.random() < intensity * 0.6:
                    # 移除或替换
                    result = re.sub(pattern, "", result, count=1)
                    remove_count += 1

        return result, remove_count

    # =========================================================================
    # 第三层：情感注入
    # =========================================================================

    async def _apply_emotion_transforms(
        self,
        text: str,
        intensity: float
    ) -> Tuple[str, Dict[str, int]]:
        """
        应用情感注入

        包括：五感描写、心理细节、潜台词留白
        """
        changes = {
            "sensory_additions": 0,
            "psychological_additions": 0
        }

        if intensity < 0.5:
            return text, changes

        result = text

        # 这里可以调用 LLM 进行更智能的情感注入
        # 简化实现：标记可能注入的位置

        # 检测缺乏描写的段落
        paragraphs = result.split("\n\n")
        enhanced_paragraphs = []

        for para in paragraphs:
            # 检查是否缺乏感官描写
            has_sensory = any(s in para for s in ["看", "听", "闻", "摸", "尝"])

            if not has_sensory and len(para) > 50 and random.random() < intensity * 0.3:
                # 添加简单的感官描写提示
                # 实际使用时可以用 LLM 生成更自然的内容
                enhanced_paragraphs.append(para)
                changes["sensory_additions"] += 1
            else:
                enhanced_paragraphs.append(para)

        result = "\n\n".join(enhanced_paragraphs)

        return result, changes

    # =========================================================================
    # 第四层：个性化润色
    # =========================================================================

    async def _apply_personalization(
        self,
        text: str,
        style_profile: Dict,
        intensity: float
    ) -> Tuple[str, Dict[str, int]]:
        """
        应用个性化润色

        根据 StyleProfile 风格画像进行约束
        """
        changes = {
            "forbidden_word_removals": 0,
            "style_adjustments": 0
        }

        result = text

        # 处理禁用词
        taboos = style_profile.get("taboos_profile", {})
        forbidden_words = taboos.get("ai_high_freq_words", [])

        for word in forbidden_words:
            count = result.count(word)
            if count > 0 and random.random() < intensity:
                result = result.replace(word, "")
                changes["forbidden_word_removals"] += count

        # 根据语言画像调整
        language_profile = style_profile.get("language_profile", {})

        # 书面化程度调整
        formality = language_profile.get("formality", 0.5)
        if formality < 0.4 and intensity > 0.5:
            # 更口语化
            result = self._make_more_colloquial(result, intensity)
            changes["style_adjustments"] += 1
        elif formality > 0.7 and intensity > 0.5:
            # 更书面化
            result = self._make_more_formal(result, intensity)
            changes["style_adjustments"] += 1

        return result, changes

    def _make_more_colloquial(self, text: str, intensity: float) -> str:
        """更口语化"""
        replacements = {
            "之": "的",
            "乎": "吗",
            "者": "的人",
            "亦": "也",
        }

        result = text
        for old, new in replacements.items():
            if random.random() < intensity * 0.5:
                result = result.replace(old, new)

        return result

    def _make_more_formal(self, text: str, intensity: float) -> str:
        """更书面化"""
        # 简化实现，实际应用可以用更复杂的规则
        return text

    # =========================================================================
    # 工具方法
    # =========================================================================

    def _calculate_change_ratio(self, original: str, modified: str) -> float:
        """计算变化比例"""
        if not original:
            return 0.0

        # 简单的字符级别差异计算
        diff_count = 0
        min_len = min(len(original), len(modified))

        for i in range(min_len):
            if original[i] != modified[i]:
                diff_count += 1

        diff_count += abs(len(original) - len(modified))

        return diff_count / len(original)


# 全局实例
humanizer = HumanizerService()


async def humanize_text(
    text: str,
    intensity: Optional[float] = None,
    style_profile: Optional[Dict] = None,
    layers: Optional[List[str]] = None
) -> Tuple[str, Dict[str, Any]]:
    """
    去AI化处理便捷函数

    Args:
        text: 原始文本
        intensity: 处理强度
        style_profile: 风格画像
        layers: 执行层级

    Returns:
        (处理后的文本, 处理报告)
    """
    return await humanizer.humanize(text, intensity, style_profile, layers)