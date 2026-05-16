"""
Cool Point Service - 爽点节奏体系服务

实现：
- 书级爽点节奏规划
- 卷级爽点规划
- 章级爽点曲线
- 场景级爽点标注
- Reviewer 节奏校验闸门
"""

import os
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.cool_point import (
    CoolPointType, CoolPointIntensity, CoolPointRhythm,
    CoolPointTemplate, NovelCoolPointPlan, VolumeCoolPointPlan,
    ChapterCoolPointPlan, SceneCoolPoint,
    DEFAULT_COOL_POINT_TEMPLATES
)

logger = logging.getLogger(__name__)


class CoolPointService:
    """
    爽点节奏服务

    提供四级爽点体系的管理和验证能力
    """

    def __init__(self, db: Session, novel_id: str):
        self.db = db
        self.novel_id = novel_id

    # =========================================================================
    # 爽点模板管理
    # =========================================================================

    async def get_templates(
        self,
        point_type: Optional[str] = None,
        limit: int = 50
    ) -> List[CoolPointTemplate]:
        """获取爽点模板"""
        query = self.db.query(CoolPointTemplate)

        if point_type:
            query = query.filter(CoolPointTemplate.point_type == point_type)

        return query.order_by(
            CoolPointTemplate.effectiveness_score.desc()
        ).limit(limit).all()

    async def create_template(
        self,
        point_type: str,
        name: str,
        description: Optional[str] = None,
        structure: Optional[List[str]] = None,
        key_elements: Optional[List[str]] = None,
        example: Optional[str] = None,
        applicable_scenarios: Optional[List[str]] = None,
        user_id: Optional[str] = None
    ) -> CoolPointTemplate:
        """创建爽点模板"""
        template = CoolPointTemplate(
            user_id=user_id,
            point_type=point_type,
            name=name,
            description=description,
            structure=structure,
            key_elements=key_elements,
            example=example,
            applicable_scenarios=applicable_scenarios
        )

        self.db.add(template)
        self.db.commit()
        self.db.refresh(template)

        return template

    async def init_default_templates(self, user_id: str):
        """初始化默认模板"""
        for template_data in DEFAULT_COOL_POINT_TEMPLATES:
            existing = self.db.query(CoolPointTemplate).filter(
                and_(
                    CoolPointTemplate.user_id == user_id,
                    CoolPointTemplate.name == template_data["name"]
                )
            ).first()

            if not existing:
                await self.create_template(
                    user_id=user_id,
                    **template_data
                )

    # =========================================================================
    # 书级爽点规划
    # =========================================================================

    async def get_novel_plan(self) -> Optional[NovelCoolPointPlan]:
        """获取书级爽点规划"""
        return self.db.query(NovelCoolPointPlan).filter(
            NovelCoolPointPlan.novel_id == self.novel_id
        ).first()

    async def create_novel_plan(
        self,
        rhythm_mode: str = CoolPointRhythm.UPGRADE_FLOW,
        cool_point_density: float = 0.3,
        overall_plan: Optional[Dict] = None,
        climax_chapters: Optional[List[Dict]] = None
    ) -> NovelCoolPointPlan:
        """创建书级爽点规划"""
        plan = NovelCoolPointPlan(
            novel_id=self.novel_id,
            rhythm_mode=rhythm_mode,
            cool_point_density=cool_point_density,
            overall_plan=overall_plan,
            climax_chapters=climax_chapters
        )

        self.db.add(plan)
        self.db.commit()
        self.db.refresh(plan)

        return plan

    async def generate_novel_plan(
        self,
        total_chapters: int,
        rhythm_mode: str = CoolPointRhythm.UPGRADE_FLOW
    ) -> NovelCoolPointPlan:
        """
        生成书级爽点规划

        根据总章节数和节奏模式自动规划
        """
        # 根据节奏模式确定爽点间隔
        interval_map = {
            CoolPointRhythm.UPGRADE_FLOW: 5,
            CoolPointRhythm.REVENGE_FLOW: 8,
            CoolPointRhythm.SLAP_FACE_FLOW: 3,
            CoolPointRhythm.HAREM_FLOW: 10,
            CoolPointRhythm.MYSTERY_FLOW: 12,
            CoolPointRhythm.BUSINESS_FLOW: 7
        }

        interval = interval_map.get(rhythm_mode, 5)

        # 规划主要爽点
        main_cool_points = []
        chapter = interval
        intensity_cycle = [6, 7, 8, 7, 9]  # 强度循环

        idx = 0
        while chapter <= total_chapters:
            main_cool_points.append({
                "chapter_range": str(chapter),
                "type": self._get_type_for_mode(rhythm_mode, idx),
                "intensity": intensity_cycle[idx % len(intensity_cycle)]
            })
            chapter += interval
            idx += 1

        # 确定高潮章节
        climax_chapters = [
            {"chapter": total_chapters // 4, "intensity": 8, "description": "第一次高潮"},
            {"chapter": total_chapters // 2, "intensity": 9, "description": "中期高潮"},
            {"chapter": total_chapters, "intensity": 10, "description": "最终高潮"}
        ]

        overall_plan = {
            "main_cool_points": main_cool_points,
            "total_cool_points": len(main_cool_points),
            "avg_interval": interval
        }

        # 创建或更新规划
        existing = await self.get_novel_plan()
        if existing:
            existing.rhythm_mode = rhythm_mode
            existing.overall_plan = overall_plan
            existing.climax_chapters = climax_chapters
            self.db.commit()
            self.db.refresh(existing)
            return existing
        else:
            return await self.create_novel_plan(
                rhythm_mode=rhythm_mode,
                overall_plan=overall_plan,
                climax_chapters=climax_chapters
            )

    def _get_type_for_mode(self, mode: str, idx: int) -> str:
        """根据节奏模式获取爽点类型"""
        type_map = {
            CoolPointRhythm.UPGRADE_FLOW: ["升级", "打脸", "升级", "逆袭"],
            CoolPointRhythm.REVENGE_FLOW: ["复仇", "打脸", "复仇", "逆袭"],
            CoolPointRhythm.SLAP_FACE_FLOW: ["打脸", "装逼", "打脸", "装逼"],
            CoolPointRhythm.HAREM_FLOW: ["感情", "打脸", "感情", "奖励"],
            CoolPointRhythm.MYSTERY_FLOW: ["解谜", "反转", "解谜", "反转"],
            CoolPointRhythm.BUSINESS_FLOW: ["逆袭", "打脸", "奖励", "逆袭"]
        }

        types = type_map.get(mode, ["打脸", "逆袭", "装逼"])
        return types[idx % len(types)]

    # =========================================================================
    # 卷级爽点规划
    # =========================================================================

    async def get_volume_plan(self, volume_number: int) -> Optional[VolumeCoolPointPlan]:
        """获取卷级爽点规划"""
        return self.db.query(VolumeCoolPointPlan).filter(
            and_(
                VolumeCoolPointPlan.novel_id == self.novel_id,
                VolumeCoolPointPlan.volume_number == volume_number
            )
        ).first()

    async def create_volume_plan(
        self,
        volume_number: int,
        volume_climax: Optional[Dict] = None,
        chapter_distribution: Optional[List[Dict]] = None
    ) -> VolumeCoolPointPlan:
        """创建卷级爽点规划"""
        plan = VolumeCoolPointPlan(
            novel_id=self.novel_id,
            volume_number=volume_number,
            volume_climax=volume_climax,
            chapter_distribution=chapter_distribution
        )

        self.db.add(plan)
        self.db.commit()
        self.db.refresh(plan)

        return plan

    # =========================================================================
    # 章级爽点规划
    # =========================================================================

    async def get_chapter_plan(self, chapter_number: int) -> Optional[ChapterCoolPointPlan]:
        """获取章级爽点规划"""
        return self.db.query(ChapterCoolPointPlan).filter(
            and_(
                ChapterCoolPointPlan.novel_id == self.novel_id,
                ChapterCoolPointPlan.chapter_number == chapter_number
            )
        ).first()

    async def create_chapter_plan(
        self,
        chapter_number: int,
        curve_pattern: str = "压抬爆收",
        cool_points: Optional[List[Dict]] = None
    ) -> ChapterCoolPointPlan:
        """创建章级爽点规划"""
        plan = ChapterCoolPointPlan(
            novel_id=self.novel_id,
            chapter_number=chapter_number,
            curve_pattern=curve_pattern,
            cool_points=cool_points
        )

        self.db.add(plan)
        self.db.commit()
        self.db.refresh(plan)

        return plan

    async def generate_chapter_curve(
        self,
        chapter_number: int,
        beat_count: int = 5
    ) -> Dict[str, Any]:
        """
        生成章节爽点曲线

        根据章节数和位置确定情绪曲线
        """
        # 确定曲线模式
        patterns = {
            "压抬爆收": [
                {"beat": 1, "mood": "压抑", "cool_potential": 0},
                {"beat": 2, "mood": "期待", "cool_potential": 3},
                {"beat": 3, "mood": "爆发", "cool_potential": 8},
                {"beat": 4, "mood": "释放", "cool_potential": 6},
                {"beat": 5, "mood": "余韵", "cool_potential": 4}
            ],
            "平爆收": [
                {"beat": 1, "mood": "平静", "cool_potential": 0},
                {"beat": 2, "mood": "铺垫", "cool_potential": 2},
                {"beat": 3, "mood": "爆发", "cool_potential": 9},
                {"beat": 4, "mood": "释放", "cool_potential": 5}
            ],
            "压爆": [
                {"beat": 1, "mood": "压抑", "cool_potential": 0},
                {"beat": 2, "mood": "更压抑", "cool_potential": 0},
                {"beat": 3, "mood": "爆发", "cool_potential": 10}
            ]
        }

        # 选择合适的模式
        curve_pattern = "压抬爆收"
        if beat_count <= 3:
            curve_pattern = "压爆"
        elif beat_count <= 4:
            curve_pattern = "平爆收"

        emotion_curve = patterns.get(curve_pattern, patterns["压抬爆收"])

        # 调整到实际的 beat 数量
        adjusted_curve = emotion_curve[:beat_count]

        return {
            "chapter_number": chapter_number,
            "curve_pattern": curve_pattern,
            "emotion_curve": adjusted_curve
        }

    # =========================================================================
    # 场景级爽点标注
    # =========================================================================

    async def create_scene_cool_point(
        self,
        chapter_number: int,
        beat_number: int,
        point_type: str,
        intensity: int,
        description: Optional[str] = None,
        key_elements: Optional[List[str]] = None,
        involved_characters: Optional[List[str]] = None
    ) -> SceneCoolPoint:
        """创建场景级爽点"""
        point = SceneCoolPoint(
            novel_id=self.novel_id,
            chapter_number=chapter_number,
            beat_number=beat_number,
            point_type=point_type,
            intensity=intensity,
            description=description,
            key_elements=key_elements,
            involved_characters=involved_characters
        )

        self.db.add(point)
        self.db.commit()
        self.db.refresh(point)

        return point

    async def get_scene_cool_points(
        self,
        chapter_number: int
    ) -> List[SceneCoolPoint]:
        """获取章节的场景爽点"""
        return self.db.query(SceneCoolPoint).filter(
            and_(
                SceneCoolPoint.novel_id == self.novel_id,
                SceneCoolPoint.chapter_number == chapter_number
            )
        ).order_by(SceneCoolPoint.beat_number).all()

    # =========================================================================
    # Reviewer 节奏校验闸门
    # =========================================================================

    async def validate_chapter_rhythm(
        self,
        chapter_number: int,
        beats: List[Dict]
    ) -> Dict[str, Any]:
        """
        验证章节节奏

        检查是否符合爽点曲线要求

        Args:
            chapter_number: 章节号
            beats: Beat 列表

        Returns:
            验证结果
        """
        result = {
            "valid": True,
            "score": 0,
            "issues": [],
            "suggestions": []
        }

        # 获取爽点规划
        plan = await self.get_chapter_plan(chapter_number)

        # 统计情绪变化
        mood_changes = 0
        cool_points_found = 0
        has_cool_point = False

        prev_mood = None
        for i, beat in enumerate(beats):
            mood = beat.get("mood", "平静")

            if prev_mood and mood != prev_mood:
                mood_changes += 1

            # 检查是否有爽点
            if self._is_cool_beat(beat):
                cool_points_found += 1
                has_cool_point = True

            prev_mood = mood

        # 评分
        # 1. 必须有情绪变化
        if mood_changes < 2:
            result["issues"].append("情绪变化不足，需要更多起伏")
            result["valid"] = False

        # 2. 必须有至少一个爽点
        if not has_cool_point:
            result["issues"].append("缺少爽点，整章情绪过于平淡")
            result["valid"] = False

        # 3. 计算评分
        result["score"] = min(10, mood_changes * 2 + cool_points_found * 3)

        # 建议
        if result["score"] < 5:
            result["suggestions"].append("建议增加更多情绪起伏和爽点场景")
        elif result["score"] < 7:
            result["suggestions"].append("节奏尚可，可以考虑增强爽点爆发力")
        else:
            result["suggestions"].append("节奏良好")

        return result

    def _is_cool_beat(self, beat: Dict) -> bool:
        """判断是否为爽点 Beat"""
        cool_indicators = ["爆发", "释放", "打脸", "逆袭", "装逼", "升级"]

        mood = beat.get("mood", "")
        content = beat.get("content", "")

        for indicator in cool_indicators:
            if indicator in mood or indicator in content:
                return True

        return False

    # =========================================================================
    # 爽点效果沉淀
    # =========================================================================

    async def save_effective_technique(
        self,
        chapter_number: int,
        cool_point: SceneCoolPoint,
        effectiveness_score: int,
        feedback: str = ""
    ):
        """
        保存有效爽点写法

        将效果好的爽点沉淀为技巧
        """
        if effectiveness_score >= 7:
            # 更新效果评估
            cool_point.effectiveness_evaluation = {
                "score": effectiveness_score,
                "feedback": feedback
            }
            self.db.commit()

            # 可以进一步将有效写法保存为技巧模板
            # ...

    async def get_cool_point_stats(self) -> Dict[str, Any]:
        """获取爽点统计"""
        # 统计场景爽点
        scene_points = self.db.query(SceneCoolPoint).filter(
            SceneCoolPoint.novel_id == self.novel_id
        ).all()

        stats = {
            "total_scene_points": len(scene_points),
            "by_type": {},
            "avg_intensity": 0,
            "high_intensity_count": 0
        }

        if scene_points:
            # 按类型统计
            for point in scene_points:
                point_type = point.point_type
                stats["by_type"][point_type] = stats["by_type"].get(point_type, 0) + 1

            # 平均强度
            stats["avg_intensity"] = sum(p.intensity for p in scene_points) / len(scene_points)

            # 高强度爽点数
            stats["high_intensity_count"] = sum(1 for p in scene_points if p.intensity >= 8)

        return stats


# 便捷函数
async def get_cool_point_service(db: Session, novel_id: str) -> CoolPointService:
    """获取爽点服务实例"""
    return CoolPointService(db, novel_id)