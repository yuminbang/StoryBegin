"""
Technique Library Service - 技巧库向量化与智能匹配

实现：
- 技巧向量化入库
- 场景-技巧智能匹配
- 写前技巧注入
- Technique Miner 技巧沉淀
"""

import os
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from app.models.technique import Technique, TechniqueCategory
from app.services.vector_store import get_vector_store, VectorStoreService

logger = logging.getLogger(__name__)


class TechniqueLibraryService:
    """
    技巧库服务

    提供技巧的向量化存储和智能匹配能力
    """

    def __init__(self, db: Session, novel_id: Optional[str] = None):
        self.db = db
        self.novel_id = novel_id
        self._vector_store: Optional[VectorStoreService] = None

    async def _get_vector_store(self) -> VectorStoreService:
        """获取向量存储实例"""
        if self._vector_store is None:
            self._vector_store = await get_vector_store()
        return self._vector_store

    # =========================================================================
    # 技巧管理
    # =========================================================================

    async def create_technique(
        self,
        title: str,
        content: str,
        user_id: str,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        applicable_scenarios: Optional[str] = None,
        trigger_conditions: Optional[str] = None,
        steps: Optional[List[str]] = None,
        example: Optional[str] = None,
        counter_example: Optional[str] = None,
        pitfalls: Optional[List[str]] = None,
        source: Optional[str] = None,
        is_active: bool = True,
        auto_vectorize: bool = True
    ) -> Technique:
        """
        创建技巧条目

        Args:
            title: 技巧名称
            content: 技巧内容描述
            user_id: 用户 ID
            category: 技巧分类
            tags: 标签列表
            applicable_scenarios: 适用场景
            trigger_conditions: 触发条件
            steps: 操作步骤
            example: 示例
            counter_example: 反例
            pitfalls: 常见误区
            source: 来源
            is_active: 是否启用
            auto_vectorize: 是否自动向量化

        Returns:
            创建的技巧对象
        """
        technique = Technique(
            user_id=user_id,
            novel_id=self.novel_id,
            title=title,
            content=content,
            category=category,
            tags=tags or [],
            applicable_scenarios=applicable_scenarios,
            trigger_conditions=trigger_conditions,
            steps=steps or [],
            example=example,
            counter_example=counter_example,
            pitfalls=pitfalls or [],
            source=source,
            is_active=is_active
        )

        self.db.add(technique)
        self.db.commit()
        self.db.refresh(technique)

        # 自动向量化
        if auto_vectorize:
            await self.vectorize_technique(technique)

        logger.info(f"Created technique: {technique.id} - {title}")
        return technique

    async def update_technique(
        self,
        technique_id: str,
        user_id: str,
        **kwargs
    ) -> Optional[Technique]:
        """更新技巧条目"""
        technique = self.db.query(Technique).filter(
            and_(
                Technique.id == technique_id,
                Technique.user_id == user_id
            )
        ).first()

        if not technique:
            return None

        # 更新字段
        for key, value in kwargs.items():
            if hasattr(technique, key):
                setattr(technique, key, value)

        self.db.commit()
        self.db.refresh(technique)

        # 重新向量化
        await self.vectorize_technique(technique)

        return technique

    async def delete_technique(
        self,
        technique_id: str,
        user_id: str
    ) -> bool:
        """删除技巧条目"""
        technique = self.db.query(Technique).filter(
            and_(
                Technique.id == technique_id,
                Technique.user_id == user_id
            )
        ).first()

        if not technique:
            return False

        # 从向量库删除
        if self.novel_id:
            vector_store = await self._get_vector_store()
            await vector_store.delete_item(
                "techniques",
                self.novel_id,
                technique_id
            )

        # 从数据库删除
        self.db.delete(technique)
        self.db.commit()

        return True

    async def get_techniques(
        self,
        user_id: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        is_active: Optional[bool] = None,
        limit: int = 50
    ) -> List[Technique]:
        """
        获取技巧列表

        Args:
            user_id: 用户 ID（可选）
            category: 分类过滤
            tags: 标签过滤
            is_active: 是否启用过滤
            limit: 返回数量限制

        Returns:
            技巧列表
        """
        query = self.db.query(Technique)

        if user_id:
            query = query.filter(Technique.user_id == user_id)

        if self.novel_id:
            # 包含全局技巧和小说特定技巧
            query = query.filter(
                or_(
                    Technique.novel_id == self.novel_id,
                    Technique.novel_id == None
                )
            )

        if category:
            query = query.filter(Technique.category == category)

        if is_active is not None:
            query = query.filter(Technique.is_active == is_active)

        techniques = query.order_by(
            Technique.effectiveness_score.desc(),
            Technique.usage_count.desc()
        ).limit(limit).all()

        # 标签过滤（在 Python 中进行）
        if tags:
            filtered = []
            for t in techniques:
                t_tags = t.tags or []
                if any(tag in t_tags for tag in tags):
                    filtered.append(t)
            return filtered

        return techniques

    # =========================================================================
    # 向量化
    # =========================================================================

    async def vectorize_technique(self, technique: Technique) -> bool:
        """
        将技巧向量化入库

        Args:
            technique: 技巧对象

        Returns:
            是否成功
        """
        if not technique.novel_id:
            # 全局技巧不需要向量化到特定小说
            return True

        vector_store = await self._get_vector_store()

        # 构建向量化内容
        doc_content = self._build_technique_document(technique)

        # 入库
        success = await vector_store.add_technique(
            novel_id=technique.novel_id,
            technique_id=technique.id,
            name=technique.title,
            description=doc_content,
            tags=technique.tags or [],
            applicable_scenarios=technique.applicable_scenarios or ""
        )

        if success:
            logger.debug(f"Vectorized technique: {technique.id}")

        return success

    def _build_technique_document(self, technique: Technique) -> str:
        """构建技巧的向量化文档内容"""
        parts = [f"技巧名称：{technique.title}"]

        if technique.category:
            parts.append(f"分类：{technique.category}")

        parts.append(f"内容：{technique.content}")

        if technique.applicable_scenarios:
            parts.append(f"适用场景：{technique.applicable_scenarios}")

        if technique.trigger_conditions:
            parts.append(f"触发条件：{technique.trigger_conditions}")

        if technique.steps:
            steps_text = "、".join(technique.steps)
            parts.append(f"操作步骤：{steps_text}")

        if technique.example:
            parts.append(f"示例：{technique.example}")

        if technique.tags:
            parts.append(f"标签：{'、'.join(technique.tags)}")

        return "\n".join(parts)

    async def vectorize_all_techniques(self, novel_id: str) -> int:
        """
        将小说的所有技巧重新向量化

        Args:
            novel_id: 小说 ID

        Returns:
            向量化数量
        """
        techniques = self.db.query(Technique).filter(
            Technique.novel_id == novel_id
        ).all()

        count = 0
        for technique in techniques:
            if await self.vectorize_technique(technique):
                count += 1

        logger.info(f"Vectorized {count} techniques for novel {novel_id}")
        return count

    # =========================================================================
    # 智能匹配
    # =========================================================================

    async def match_techniques_for_scene(
        self,
        scene_description: str,
        beat_type: Optional[str] = None,
        mood: Optional[str] = None,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        为场景智能匹配技巧

        Args:
            scene_description: 场景描述
            beat_type: Beat 类型（Action/Reaction/Conflict/Outcome）
            mood: 情绪基调
            top_k: 返回数量

        Returns:
            匹配的技巧列表
        """
        if not self.novel_id:
            return []

        vector_store = await self._get_vector_store()

        # 构建查询文本
        query_text = scene_description
        if beat_type:
            query_text += f" {beat_type}"
        if mood:
            query_text += f" {mood}"

        # 语义检索
        results = await vector_store.search_techniques(
            novel_id=self.novel_id,
            query=query_text,
            n_results=top_k * 2  # 多取一些用于过滤
        )

        # 格式化结果
        matched = []
        for result in results:
            # 获取完整技巧信息
            technique_id = result.get("metadata", {}).get("technique_id")
            if technique_id:
                technique = self.db.query(Technique).filter(
                    Technique.id == technique_id
                ).first()

                if technique:
                    matched.append({
                        "id": technique.id,
                        "title": technique.title,
                        "category": technique.category,
                        "content": technique.content,
                        "applicable_scenarios": technique.applicable_scenarios,
                        "steps": technique.steps or [],
                        "example": technique.example,
                        "tags": technique.tags or [],
                        "score": 1 - result.get("distance", 0),  # 转换为相似度
                        "usage_count": technique.usage_count
                    })

        # 按相似度排序并限制数量
        matched.sort(key=lambda x: x["score"], reverse=True)
        return matched[:top_k]

    async def get_techniques_for_beat(
        self,
        beat: Dict[str, Any],
        max_techniques: int = 3
    ) -> List[Dict[str, Any]]:
        """
        为 Beat 推荐技巧

        Args:
            beat: Beat 信息（包含 action, reaction, conflict, outcome 等）
            max_techniques: 最大推荐数量

        Returns:
            推荐技巧列表
        """
        # 构建场景描述
        scene_parts = []

        if beat.get("action"):
            scene_parts.append(beat["action"])
        if beat.get("conflict"):
            scene_parts.append(beat["conflict"])
        if beat.get("mood"):
            scene_parts.append(f"情绪：{beat['mood']}")

        scene_description = " ".join(scene_parts)

        if not scene_description:
            return []

        return await self.match_techniques_for_scene(
            scene_description=scene_description,
            beat_type=beat.get("type"),
            mood=beat.get("mood"),
            top_k=max_techniques
        )

    async def get_techniques_for_chapter(
        self,
        chapter_summary: str,
        beat_sheet: Optional[List[Dict]] = None,
        max_techniques: int = 5
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        为章节获取推荐技巧

        Args:
            chapter_summary: 章节摘要
            beat_sheet: Beat Sheet
            max_techniques: 每类最大数量

        Returns:
            按类别分组的技巧推荐
        """
        result = {
            "scene_techniques": [],
            "overall_techniques": []
        }

        # 基于章节整体内容的技巧推荐
        result["overall_techniques"] = await self.match_techniques_for_scene(
            scene_description=chapter_summary,
            top_k=max_techniques
        )

        # 基于 Beat Sheet 的技巧推荐
        if beat_sheet:
            all_beat_techniques = []
            for beat in beat_sheet[:3]:  # 只处理前 3 个 Beat
                beat_techniques = await self.get_techniques_for_beat(
                    beat=beat,
                    max_techniques=2
                )
                all_beat_techniques.extend(beat_techniques)

            # 去重
            seen_ids = set()
            unique_techniques = []
            for tech in all_beat_techniques:
                if tech["id"] not in seen_ids:
                    seen_ids.add(tech["id"])
                    unique_techniques.append(tech)

            result["scene_techniques"] = unique_techniques[:max_techniques]

        return result

    # =========================================================================
    # 写前技巧注入
    # =========================================================================

    async def build_technique_prompt_context(
        self,
        chapter_summary: str,
        beat_sheet: Optional[List[Dict]] = None,
        max_techniques: int = 5,
        max_tokens: int = 800
    ) -> str:
        """
        构建技巧注入 Prompt

        Args:
            chapter_summary: 章节摘要
            beat_sheet: Beat Sheet
            max_techniques: 最大技巧数量
            max_tokens: 最大 Token 预算

        Returns:
            格式化的技巧提示文本
        """
        techniques = await self.get_techniques_for_chapter(
            chapter_summary=chapter_summary,
            beat_sheet=beat_sheet,
            max_techniques=max_techniques
        )

        parts = []

        # 整体技巧推荐
        overall = techniques.get("overall_techniques", [])
        if overall:
            parts.append("【本章推荐技巧】")
            for i, tech in enumerate(overall[:3], 1):
                tech_text = f"{i}. {tech['title']}"
                if tech.get("applicable_scenarios"):
                    tech_text += f"\n   适用：{tech['applicable_scenarios'][:100]}"
                if tech.get("steps"):
                    steps = tech["steps"][:2]
                    tech_text += f"\n   步骤：{' → '.join(steps)}"
                parts.append(tech_text)

        # 场景特定技巧
        scene_techs = techniques.get("scene_techniques", [])
        if scene_techs:
            parts.append("\n【场景技巧提示】")
            for tech in scene_techs[:2]:
                parts.append(f"- {tech['title']}: {tech['content'][:100]}")

        return "\n".join(parts)

    # =========================================================================
    # Technique Miner - 从复盘提炼新技巧
    # =========================================================================

    async def mine_technique_from_postmortem(
        self,
        chapter_id: str,
        chapter_number: int,
        postmortem_data: Dict[str, Any],
        user_id: str
    ) -> List[Technique]:
        """
        从章节复盘中提炼技巧

        Args:
            chapter_id: 章节 ID
            chapter_number: 章节号
            postmortem_data: 复盘数据
            user_id: 用户 ID

        Returns:
            提炼出的技巧列表
        """
        mined_techniques = []

        # 从复盘数据中提取有效写法
        effective_techniques = postmortem_data.get("techniques_mined", [])

        for tech_data in effective_techniques:
            # 检查是否已存在类似技巧
            existing = await self._find_similar_technique(
                tech_data.get("name", ""),
                tech_data.get("content", "")
            )

            if existing:
                # 更新使用次数和效果评分
                existing.usage_count += 1
                if tech_data.get("was_effective"):
                    existing.effectiveness_score = min(10, existing.effectiveness_score + 1)
                self.db.commit()
                continue

            # 创建新技巧
            technique = await self.create_technique(
                title=tech_data.get("name", f"章节{chapter_number}提炼技巧"),
                content=tech_data.get("content", ""),
                user_id=user_id,
                category=tech_data.get("category"),
                tags=tech_data.get("tags", []),
                applicable_scenarios=tech_data.get("applicable_scenarios"),
                steps=tech_data.get("steps"),
                example=tech_data.get("example"),
                source=f"章节{chapter_number}复盘自动提炼",
                is_active=True,
                auto_vectorize=True
            )

            mined_techniques.append(technique)

        if mined_techniques:
            logger.info(f"Mined {len(mined_techniques)} techniques from chapter {chapter_number}")

        return mined_techniques

    async def _find_similar_technique(
        self,
        name: str,
        content: str,
        similarity_threshold: float = 0.85
    ) -> Optional[Technique]:
        """查找相似技巧"""
        if not self.novel_id:
            return None

        vector_store = await self._get_vector_store()

        results = await vector_store.search_techniques(
            novel_id=self.novel_id,
            query=f"{name} {content}",
            n_results=1
        )

        if results:
            distance = results[0].get("distance", 1)
            similarity = 1 - distance

            if similarity >= similarity_threshold:
                technique_id = results[0].get("metadata", {}).get("technique_id")
                if technique_id:
                    return self.db.query(Technique).filter(
                        Technique.id == technique_id
                    ).first()

        return None

    # =========================================================================
    # 统计与分析
    # =========================================================================

    async def get_technique_stats(self) -> Dict[str, Any]:
        """获取技巧库统计"""
        query = self.db.query(Technique)

        if self.novel_id:
            query = query.filter(
                or_(
                    Technique.novel_id == self.novel_id,
                    Technique.novel_id == None
                )
            )

        techniques = query.all()

        stats = {
            "total_count": len(techniques),
            "active_count": sum(1 for t in techniques if t.is_active),
            "by_category": {},
            "avg_effectiveness": 0,
            "top_used": []
        }

        # 按分类统计
        for t in techniques:
            cat = t.category or "未分类"
            stats["by_category"][cat] = stats["by_category"].get(cat, 0) + 1

        # 平均效果评分
        if techniques:
            scores = [t.effectiveness_score for t in techniques if t.effectiveness_score]
            stats["avg_effectiveness"] = sum(scores) / len(scores) if scores else 0

        # 使用次数最多的技巧
        sorted_by_usage = sorted(techniques, key=lambda t: t.usage_count, reverse=True)
        stats["top_used"] = [{
            "id": t.id,
            "title": t.title,
            "usage_count": t.usage_count
        } for t in sorted_by_usage[:5]]

        return stats

    async def record_technique_usage(self, technique_id: str) -> bool:
        """记录技巧使用"""
        technique = self.db.query(Technique).filter(
            Technique.id == technique_id
        ).first()

        if technique:
            technique.usage_count += 1
            self.db.commit()
            return True

        return False


# 便捷函数
async def get_technique_library(
    db: Session,
    novel_id: Optional[str] = None
) -> TechniqueLibraryService:
    """获取技巧库服务实例"""
    return TechniqueLibraryService(db, novel_id)