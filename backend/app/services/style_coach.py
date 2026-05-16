"""
Style Coach Service - 风格画像多维化与 Style Coach

实现：
- 风格卡翻译为本章约束清单
- 风格强度控制
- 预置风格库管理
- 多风格混合
- 写前风格注入
"""

import os
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from app.models.author_style import AuthorStyle, PresetStyle, AnalysisStatus

logger = logging.getLogger(__name__)


# 风格强度常量
class StyleIntensity:
    SUBTLE = 0.3      # 微妙风格
    MODERATE = 0.6    # 适中风格
    STRONG = 0.9      # 强烈风格

    @classmethod
    def get_label(cls, value: float) -> str:
        if value <= 0.4:
            return "subtle"
        elif value <= 0.7:
            return "moderate"
        else:
            return "strong"


class StyleCoachService:
    """
    风格教练服务

    提供风格约束、注入、混合等能力
    """

    def __init__(self, db: Session, novel_id: Optional[str] = None):
        self.db = db
        self.novel_id = novel_id

    # =========================================================================
    # 风格管理
    # =========================================================================

    async def get_style(self, style_id: str) -> Optional[AuthorStyle]:
        """获取风格"""
        return self.db.query(AuthorStyle).filter(
            AuthorStyle.id == style_id
        ).first()

    async def get_novel_style(self) -> Optional[AuthorStyle]:
        """获取小说关联的风格"""
        if not self.novel_id:
            return None

        return self.db.query(AuthorStyle).filter(
            AuthorStyle.novel_id == self.novel_id
        ).first()

    async def create_style(
        self,
        name: str,
        user_id: str,
        sample_texts: List[str],
        author_name: Optional[str] = None,
        description: Optional[str] = None,
        intensity: float = StyleIntensity.MODERATE,
        novel_id: Optional[str] = None
    ) -> AuthorStyle:
        """创建风格"""
        style = AuthorStyle(
            user_id=user_id,
            novel_id=novel_id or self.novel_id,
            name=name,
            author_name=author_name or name,
            description=description,
            sample_texts=sample_texts,
            intensity=intensity,
            is_preset=False,
            status=AnalysisStatus.PENDING
        )

        self.db.add(style)
        self.db.commit()
        self.db.refresh(style)

        return style

    async def create_preset_style(
        self,
        preset_name: str,
        user_id: str,
        novel_id: Optional[str] = None,
        intensity: float = StyleIntensity.MODERATE
    ) -> AuthorStyle:
        """创建预置风格"""
        if preset_name not in PresetStyle.all():
            raise ValueError(f"Unknown preset style: {preset_name}")

        # 获取预置画像
        default_profile = PresetStyle.get_default_profile(preset_name)

        style = AuthorStyle(
            user_id=user_id,
            novel_id=novel_id or self.novel_id,
            name=preset_name,
            author_name=preset_name,
            description=f"预置风格: {preset_name}",
            sample_texts=[],
            intensity=intensity,
            is_preset=True,
            status=AnalysisStatus.COMPLETED,
            narration_profile=default_profile.get("narration_profile"),
            language_profile=default_profile.get("language_profile"),
            pacing_profile=default_profile.get("pacing_profile"),
            markers_profile=default_profile.get("markers_profile"),
            taboos_profile=default_profile.get("taboos_profile")
        )

        self.db.add(style)
        self.db.commit()
        self.db.refresh(style)

        return style

    async def update_style_intensity(
        self,
        style_id: str,
        intensity: float
    ) -> Optional[AuthorStyle]:
        """更新风格强度"""
        style = await self.get_style(style_id)
        if not style:
            return None

        style.intensity = max(0.0, min(1.0, intensity))
        self.db.commit()
        self.db.refresh(style)

        return style

    async def mix_styles(
        self,
        style_ids: List[str],
        weights: Optional[List[float]] = None,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        混合多个风格

        Args:
            style_ids: 风格 ID 列表
            weights: 权重列表（归一化）
            user_id: 用户 ID

        Returns:
            混合后的风格画像
        """
        styles = []
        for sid in style_ids:
            style = await self.get_style(sid)
            if style:
                styles.append(style)

        if not styles:
            return {}

        # 默认等权重
        if not weights:
            weights = [1.0 / len(styles)] * len(styles)
        else:
            # 归一化
            total = sum(weights)
            weights = [w / total for w in weights]

        # 混合各维度
        mixed_profile = {
            "narration_profile": self._mix_profiles(
                [s.narration_profile or {} for s in styles],
                weights
            ),
            "language_profile": self._mix_profiles(
                [s.language_profile or {} for s in styles],
                weights
            ),
            "pacing_profile": self._mix_profiles(
                [s.pacing_profile or {} for s in styles],
                weights
            ),
            "markers_profile": self._mix_markers(
                [s.markers_profile or {} for s in styles],
                weights
            ),
            "taboos_profile": self._merge_taboos(
                [s.taboos_profile or {} for s in styles]
            ),
            "mixed_styles": [
                {"style_id": s.id, "weight": w}
                for s, w in zip(styles, weights)
            ],
            "mixed_intensity": sum(
                s.intensity * w for s, w in zip(styles, weights)
            )
        }

        return mixed_profile

    def _mix_profiles(self, profiles: List[Dict], weights: List[float]) -> Dict:
        """混合数值型风格画像"""
        if not profiles:
            return {}

        result = {}
        all_keys = set()
        for p in profiles:
            all_keys.update(p.keys())

        for key in all_keys:
            values = [p.get(key) for p in profiles if p.get(key) is not None]
            if not values:
                continue

            # 数值类型加权平均
            if all(isinstance(v, (int, float)) for v in values):
                weight_vals = [(profiles[i].get(key, 0), weights[i])
                               for i in range(len(profiles))
                               if profiles[i].get(key) is not None]
                result[key] = sum(v * w for v, w in weight_vals)
            # 字符串类型取权重最大的
            elif all(isinstance(v, str) for v in values):
                max_idx = max(range(len(values)), key=lambda i: weights[profiles.index(
                    next(p for p in profiles if p.get(key) == values[i])
                )])
                result[key] = values[max_idx]
            # 列表类型合并
            elif all(isinstance(v, list) for v in values):
                result[key] = sum(values, [])

        return result

    def _mix_markers(self, profiles: List[Dict], weights: List[float]) -> Dict:
        """混合标记画像"""
        result = {}

        # 合并口头禅
        all_catchphrases = []
        for p in profiles:
            catchphrases = p.get("catchphrases", [])
            all_catchphrases.extend(catchphrases)
        result["catchphrases"] = list(set(all_catchphrases))[:10]

        # 合并常用意象
        all_images = []
        for p in profiles:
            images = p.get("common_images", [])
            all_images.extend(images)
        result["common_images"] = list(set(all_images))[:10]

        # 其他字段加权混合
        for key in ["punctuation_habits", "dialogue_ending_preference"]:
            values = [p.get(key) for p in profiles if p.get(key)]
            if values:
                result[key] = values[0]  # 取第一个

        return result

    def _merge_taboos(self, profiles: List[Dict]) -> Dict:
        """合并禁忌画像（取并集）"""
        result = {}

        for key in ["template_expressions", "ai_high_freq_words", "forbidden_structures"]:
            all_items = []
            for p in profiles:
                items = p.get(key, [])
                all_items.extend(items)
            result[key] = list(set(all_items))

        return result

    # =========================================================================
    # 风格约束清单生成
    # =========================================================================

    async def generate_chapter_constraints(
        self,
        style_id: str,
        chapter_number: int,
        chapter_summary: Optional[str] = None,
        beat_sheet: Optional[List[Dict]] = None,
        additional_constraints: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        将风格卡翻译为本章约束清单

        Args:
            style_id: 风格 ID
            chapter_number: 章节号
            chapter_summary: 章节摘要
            beat_sheet: Beat Sheet
            additional_constraints: 额外约束

        Returns:
            章节约束清单
        """
        style = await self.get_style(style_id)
        if not style:
            return {}

        intensity = style.intensity
        intensity_label = StyleIntensity.get_label(intensity)

        constraints = {
            "chapter_number": chapter_number,
            "style_name": style.name,
            "style_intensity": intensity,
            "intensity_level": intensity_label,

            # 叙述约束
            "narration_constraints": self._build_narration_constraints(
                style.narration_profile or {},
                intensity
            ),

            # 语言约束
            "language_constraints": self._build_language_constraints(
                style.language_profile or {},
                intensity
            ),

            # 节奏约束
            "pacing_constraints": self._build_pacing_constraints(
                style.pacing_profile or {},
                intensity
            ),

            # 标记约束
            "marker_constraints": self._build_marker_constraints(
                style.markers_profile or {},
                intensity
            ),

            # 禁忌清单
            "taboo_list": self._build_taboo_list(
                style.taboos_profile or {},
                intensity
            )
        }

        # 合并额外约束
        if additional_constraints:
            constraints["additional"] = additional_constraints

        return constraints

    def _build_narration_constraints(
        self,
        profile: Dict,
        intensity: float
    ) -> Dict[str, Any]:
        """构建叙述约束"""
        constraints = {}

        perspective = profile.get("perspective", "第三人称")
        constraints["perspective"] = perspective
        constraints["perspective_enforcement"] = f"必须使用{perspective}"

        closeness = profile.get("closeness", 0.5)
        if closeness > 0.7:
            constraints["narrative_distance"] = "贴身视角，深入角色内心"
        elif closeness > 0.4:
            constraints["narrative_distance"] = "适中距离，适当内心戏"
        else:
            constraints["narrative_distance"] = "远距离视角，客观叙述"

        inner_ratio = profile.get("inner_monologue_ratio", 0.2)
        constraints["inner_monologue_budget"] = f"内心戏比例约 {int(inner_ratio * 100)}%"

        return constraints

    def _build_language_constraints(
        self,
        profile: Dict,
        intensity: float
    ) -> Dict[str, Any]:
        """构建语言约束"""
        constraints = {}

        formality = profile.get("formality", 0.5)
        if formality > 0.7:
            constraints["formality_level"] = "高度书面化，避免口语"
        elif formality > 0.4:
            constraints["formality_level"] = "适中书面化，可适当口语"
        else:
            constraints["formality_level"] = "可接受口语化表达"

        ratio = profile.get("long_short_sentence_ratio", 0.5)
        if ratio > 0.6:
            constraints["sentence_preference"] = "偏好长句，注意节奏变化"
        elif ratio < 0.4:
            constraints["sentence_preference"] = "偏好短句，保持节奏紧凑"
        else:
            constraints["sentence_preference"] = "长短句搭配，节奏自然"

        metaphor_density = profile.get("metaphor_density", 0.3)
        constraints["metaphor_frequency"] = f"每 {int(1000 / (metaphor_density + 0.1))} 字左右出现一个比喻"

        forbidden_words = profile.get("forbidden_words", [])
        if forbidden_words and intensity > 0.5:
            constraints["forbidden_words"] = forbidden_words[:20]

        return constraints

    def _build_pacing_constraints(
        self,
        profile: Dict,
        intensity: float
    ) -> Dict[str, Any]:
        """构建节奏约束"""
        constraints = {}

        interval = profile.get("progress_interval", 1000)
        constraints["progress_requirement"] = f"每 {interval} 字必须有情节推进"

        turn_pref = profile.get("turn_preference", 0.5)
        if turn_pref > 0.6:
            constraints["turn_style"] = "偏好情节转折，制造意外"
        else:
            constraints["turn_style"] = "平稳推进，自然转折"

        info_req = profile.get("info_increment_requirement", True)
        if info_req and intensity > 0.5:
            constraints["info_requirement"] = "每个场景需有信息增量"

        return constraints

    def _build_marker_constraints(
        self,
        profile: Dict,
        intensity: float
    ) -> Dict[str, Any]:
        """构建标记约束"""
        constraints = {}

        catchphrases = profile.get("catchphrases", [])
        if catchphrases and intensity > 0.4:
            constraints["use_catchphrases"] = catchphrases[:5]
            constraints["catchphrase_frequency"] = f"每章可使用 {int(intensity * 3) + 1} 次"

        images = profile.get("common_images", [])
        if images and intensity > 0.4:
            constraints["use_images"] = images[:5]

        return constraints

    def _build_taboo_list(
        self,
        profile: Dict,
        intensity: float
    ) -> Dict[str, List[str]]:
        """构建禁忌清单"""
        taboos = {}

        # AI 高频词
        ai_words = profile.get("ai_high_freq_words", [])
        if ai_words and intensity > 0.3:
            taboos["avoid_ai_words"] = ai_words[:15]

        # 模板表达
        templates = profile.get("template_expressions", [])
        if templates and intensity > 0.4:
            taboos["avoid_templates"] = templates[:10]

        # 禁用句式
        structures = profile.get("forbidden_structures", [])
        if structures and intensity > 0.5:
            taboos["avoid_structures"] = structures[:5]

        return taboos

    # =========================================================================
    # 写前风格注入
    # =========================================================================

    async def build_style_prompt_context(
        self,
        style_id: str,
        chapter_number: int,
        chapter_summary: Optional[str] = None,
        max_tokens: int = 500
    ) -> str:
        """
        构建风格注入 Prompt

        Args:
            style_id: 风格 ID
            chapter_number: 章节号
            chapter_summary: 章节摘要
            max_tokens: 最大 Token 预算

        Returns:
            格式化的风格提示文本
        """
        constraints = await self.generate_chapter_constraints(
            style_id=style_id,
            chapter_number=chapter_number,
            chapter_summary=chapter_summary
        )

        if not constraints:
            return ""

        parts = []

        # 风格信息
        parts.append(f"【风格约束: {constraints.get('style_name', '默认')}】")
        parts.append(f"强度: {constraints.get('intensity_level', 'moderate')}")

        # 叙述约束
        narration = constraints.get("narration_constraints", {})
        if narration:
            parts.append(f"\n叙述: {narration.get('perspective_enforcement', '')}")
            parts.append(f"距离: {narration.get('narrative_distance', '')}")

        # 语言约束
        language = constraints.get("language_constraints", {})
        if language:
            parts.append(f"\n语言: {language.get('formality_level', '')}")
            parts.append(f"句式: {language.get('sentence_preference', '')}")

        # 节奏约束
        pacing = constraints.get("pacing_constraints", {})
        if pacing:
            parts.append(f"\n节奏: {pacing.get('progress_requirement', '')}")

        # 标记约束
        markers = constraints.get("marker_constraints", {})
        if markers.get("use_catchphrases"):
            parts.append(f"\n口头禅: {', '.join(markers['use_catchphrases'][:3])}")

        # 禁忌清单
        taboos = constraints.get("taboo_list", {})
        if taboos.get("avoid_ai_words"):
            parts.append(f"\n禁用词: {', '.join(taboos['avoid_ai_words'][:5])}")

        return "\n".join(parts)

    # =========================================================================
    # 风格分析辅助
    # =========================================================================

    async def analyze_sample_texts(
        self,
        sample_texts: List[str]
    ) -> Dict[str, Any]:
        """
        分析文本样本，提取风格画像

        Args:
            sample_texts: 样本文本列表

        Returns:
            提取的风格画像
        """
        # 这里可以调用 LLM 进行分析
        # 简化实现：返回基本分析结果
        total_words = sum(len(text) for text in sample_texts)

        profile = {
            "sample_count": len(sample_texts),
            "total_words": total_words,
            "narration_profile": {
                "perspective": "第三人称",
                "closeness": 0.6,
                "inner_monologue_ratio": 0.2
            },
            "language_profile": {
                "formality": 0.5,
                "long_short_sentence_ratio": 0.5,
                "colloquial_density": 0.3,
                "metaphor_density": 0.4
            },
            "pacing_profile": {
                "progress_interval": 1000,
                "turn_preference": 0.5,
                "info_increment_requirement": True
            }
        }

        return profile

    # =========================================================================
    # 同步风格分析方法（供工具调用）
    # =========================================================================

    def analyze_style(self, sample_text: str) -> Dict[str, Any]:
        """
        分析文本风格（同步方法，供工具调用）

        Args:
            sample_text: 样本文本

        Returns:
            风格画像字典
        """
        import re

        # 基本文本分析
        text_length = len(sample_text)
        paragraphs = [p for p in sample_text.split('\n\n') if p.strip()]
        sentences = re.split(r'[。！？\n]', sample_text)
        sentences = [s.strip() for s in sentences if s.strip()]

        # 叙述分析
        perspective = "第三人称"
        if any(p in sample_text for p in ["我", "我们"]):
            first_person_count = sample_text.count("我") + sample_text.count("我们")
            if first_person_count > text_length / 100:
                perspective = "第一人称"

        # 内心戏比例
        inner_markers = ["想", "觉得", "感觉", "心中", "暗道", "心道", "思忖", "思索"]
        inner_count = sum(sample_text.count(m) for m in inner_markers)
        inner_ratio = min(0.5, inner_count / max(1, len(sentences)) * 0.3)

        # 语言分析
        long_sentences = [s for s in sentences if len(s) > 50]
        short_sentences = [s for s in sentences if len(s) < 20]
        long_short_ratio = len(long_sentences) / max(1, len(short_sentences))

        # 口语化程度
        colloquial_markers = ["呢", "啊", "吧", "嘛", "哦", "呀"]
        colloquial_count = sum(sample_text.count(m) for m in colloquial_markers)
        colloquial_density = min(1.0, colloquial_count / max(1, text_length / 100))

        # 比喻密度
        metaphor_markers = ["像", "如同", "仿佛", "宛如", "好似", "犹如"]
        metaphor_count = sum(sample_text.count(m) for m in metaphor_markers)
        metaphor_density = min(1.0, metaphor_count / max(1, len(paragraphs) / 3))

        # 对话比例
        dialogue_markers = ['「', '」', '"', '"']
        dialogue_count = sum(sample_text.count(m) for m in dialogue_markers) // 2
        dialogue_ratio = min(0.5, dialogue_count / max(1, len(sentences)))

        # 构建风格画像
        style_profile = {
            "narration": {
                "perspective": perspective,
                "closeness": 0.5 + inner_ratio,
                "inner_monologue_ratio": round(inner_ratio, 2),
                "dialogue_ratio": round(dialogue_ratio, 2),
                "summary": f"{perspective}视角，内心戏比例{int(inner_ratio*100)}%"
            },
            "language": {
                "formality": 0.5 - colloquial_density * 0.3,
                "long_short_sentence_ratio": round(long_short_ratio, 2),
                "colloquial_density": round(colloquial_density, 2),
                "metaphor_density": round(metaphor_density, 2),
                "summary": f"书面化程度中等，比喻密度{int(metaphor_density*100)}%"
            },
            "rhythm": {
                "progress_interval": 1000,
                "turn_preference": 0.5,
                "info_increment_requirement": True,
                "summary": "每800-1500字推进剧情或信息增量"
            },
            "markers": {
                "catchphrases": self._extract_catchphrases(sample_text),
                "common_images": self._extract_images(sample_text),
                "punctuation_habits": self._analyze_punctuation(sample_text),
                "dialogue_ending_preference": "多样"
            },
            "taboos": {
                "template_expressions": [
                    "眼中闪过一丝",
                    "嘴角勾起一抹",
                    "心中暗暗发誓",
                    "不禁"
                ],
                "ai_high_freq_words": [
                    "仿佛", "似乎", "如同", "宛如",
                    "令人", "让人", "使人",
                    "无比", "极其", "格外"
                ],
                "forbidden_structures": [
                    "不仅...而且...",
                    "之所以...是因为...",
                    "正如...所言..."
                ]
            },
            "text_length": text_length,
            "paragraph_count": len(paragraphs),
            "sentence_count": len(sentences)
        }

        return style_profile

    def _extract_catchphrases(self, text: str) -> List[str]:
        """提取口头禅"""
        catchphrases = []

        # 常见口头禅模式
        patterns = [
            r'「([^」]{2,6})」',  # 对话中的短语
        ]

        # 简化实现：提取高频短语
        # 实际应用中可以用更复杂的 NLP 分析
        return catchphrases[:5] if catchphrases else ["待分析"]

    def _extract_images(self, text: str) -> List[str]:
        """提取常用意象"""
        # 常见意象关键词
        image_keywords = [
            "月光", "星辰", "风云", "雷电", "火焰", "寒冰",
            "剑", "刀", "血", "影", "魂", "魄",
            "山", "水", "云", "雾", "风", "雨"
        ]

        found_images = [img for img in image_keywords if img in text]
        return found_images[:10] if found_images else ["待分析"]

    def _analyze_punctuation(self, text: str) -> Dict[str, int]:
        """分析标点使用习惯"""
        return {
            "exclamation": text.count('！'),
            "question": text.count('？'),
            "ellipsis": text.count('……'),
            "comma": text.count('，')
        }

    def create_style_from_analysis(
        self,
        novel_id: str,
        name: str,
        style_profile: Dict[str, Any],
        user_id: Optional[str] = None
    ) -> AuthorStyle:
        """
        从分析结果创建风格记录

        Args:
            novel_id: 小说ID
            name: 风格名称
            style_profile: 风格画像
            user_id: 用户ID

        Returns:
            创建的风格记录
        """
        from app.models.novel import Novel

        # 获取用户ID
        if not user_id:
            novel = self.db.query(Novel).filter(Novel.id == novel_id).first()
            user_id = novel.user_id if novel else None

        style = AuthorStyle(
            user_id=user_id,
            novel_id=novel_id,
            name=name,
            author_name=name,
            description=f"从样本文本提取的风格: {name}",
            sample_texts=[],
            intensity=StyleIntensity.MODERATE,
            is_preset=False,
            status=AnalysisStatus.COMPLETED,
            narration_profile=style_profile.get("narration", {}),
            language_profile=style_profile.get("language", {}),
            pacing_profile=style_profile.get("rhythm", {}),
            markers_profile=style_profile.get("markers", {}),
            taboos_profile=style_profile.get("taboos", {})
        )

        self.db.add(style)
        self.db.commit()
        self.db.refresh(style)

        return style


# 便捷函数
async def get_style_coach(
    db: Session,
    novel_id: Optional[str] = None
) -> StyleCoachService:
    """获取风格教练服务实例"""
    return StyleCoachService(db, novel_id)