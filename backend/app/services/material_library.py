"""
Material Library Service - 素材库向量化与智能引用

实现：
- 素材向量化入库
- 场景语义检索
- 素材使用上限配置
- Material Curator 沉淀金句/意象
- 自动提示机制
"""

import os
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from app.models.material import Material, MaterialCategory
from app.services.vector_store import get_vector_store, VectorStoreService

logger = logging.getLogger(__name__)


class MaterialLibraryService:
    """
    素材库服务

    提供素材的向量化存储和智能召回能力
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
    # 素材管理
    # =========================================================================

    async def create_material(
        self,
        content: str,
        user_id: str,
        title: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        source: Optional[str] = None,
        max_usage_limit: int = 3,
        quality_score: int = 5,
        is_active: bool = True,
        auto_vectorize: bool = True
    ) -> Material:
        """
        创建素材条目

        Args:
            content: 素材内容
            user_id: 用户 ID
            title: 素材标题
            category: 素材分类
            tags: 标签列表
            source: 来源
            max_usage_limit: 使用上限
            quality_score: 质量评分
            is_active: 是否启用
            auto_vectorize: 是否自动向量化

        Returns:
            创建的素材对象
        """
        material = Material(
            user_id=user_id,
            novel_id=self.novel_id,
            title=title or content[:50],
            content=content,
            category=category,
            tags=tags or [],
            source=source,
            max_usage_limit=max_usage_limit,
            quality_score=quality_score,
            is_active=is_active
        )

        self.db.add(material)
        self.db.commit()
        self.db.refresh(material)

        # 自动向量化
        if auto_vectorize and self.novel_id:
            await self.vectorize_material(material)

        logger.info(f"Created material: {material.id}")
        return material

    async def update_material(
        self,
        material_id: str,
        user_id: str,
        **kwargs
    ) -> Optional[Material]:
        """更新素材条目"""
        material = self.db.query(Material).filter(
            and_(
                Material.id == material_id,
                Material.user_id == user_id
            )
        ).first()

        if not material:
            return None

        # 更新字段
        for key, value in kwargs.items():
            if hasattr(material, key):
                setattr(material, key, value)

        self.db.commit()
        self.db.refresh(material)

        # 重新向量化
        if self.novel_id:
            await self.vectorize_material(material)

        return material

    async def delete_material(
        self,
        material_id: str,
        user_id: str
    ) -> bool:
        """删除素材条目"""
        material = self.db.query(Material).filter(
            and_(
                Material.id == material_id,
                Material.user_id == user_id
            )
        ).first()

        if not material:
            return False

        # 从向量库删除
        if material.novel_id:
            vector_store = await self._get_vector_store()
            await vector_store.delete_item(
                "materials",
                material.novel_id,
                material_id
            )

        # 从数据库删除
        self.db.delete(material)
        self.db.commit()

        return True

    async def get_materials(
        self,
        user_id: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        is_active: Optional[bool] = None,
        limit: int = 50
    ) -> List[Material]:
        """
        获取素材列表

        Args:
            user_id: 用户 ID（可选）
            category: 分类过滤
            tags: 标签过滤
            is_active: 是否启用过滤
            limit: 返回数量限制

        Returns:
            素材列表
        """
        query = self.db.query(Material)

        if user_id:
            query = query.filter(Material.user_id == user_id)

        if self.novel_id:
            # 包含全局素材和小说特定素材
            query = query.filter(
                or_(
                    Material.novel_id == self.novel_id,
                    Material.novel_id == None
                )
            )

        if category:
            query = query.filter(Material.category == category)

        if is_active is not None:
            query = query.filter(Material.is_active == is_active)

        materials = query.order_by(
            Material.quality_score.desc(),
            Material.created_at.desc()
        ).limit(limit).all()

        # 标签过滤（在 Python 中进行）
        if tags:
            filtered = []
            for m in materials:
                m_tags = m.tags or []
                if any(tag in m_tags for tag in tags):
                    filtered.append(m)
            return filtered

        return materials

    # =========================================================================
    # 向量化
    # =========================================================================

    async def vectorize_material(self, material: Material) -> bool:
        """
        将素材向量化入库

        Args:
            material: 素材对象

        Returns:
            是否成功
        """
        if not material.novel_id:
            return True

        vector_store = await self._get_vector_store()

        # 入库
        success = await vector_store.add_material(
            novel_id=material.novel_id,
            material_id=material.id,
            content=material.content,
            category=material.category or "未分类",
            tags=material.tags or []
        )

        if success:
            logger.debug(f"Vectorized material: {material.id}")

        return success

    async def vectorize_all_materials(self, novel_id: str) -> int:
        """
        将小说的所有素材重新向量化

        Args:
            novel_id: 小说 ID

        Returns:
            向量化数量
        """
        materials = self.db.query(Material).filter(
            Material.novel_id == novel_id
        ).all()

        count = 0
        for material in materials:
            if await self.vectorize_material(material):
                count += 1

        logger.info(f"Vectorized {count} materials for novel {novel_id}")
        return count

    # =========================================================================
    # 场景语义检索
    # =========================================================================

    async def search_materials_for_scene(
        self,
        scene_description: str,
        category: Optional[str] = None,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        为场景检索素材

        Args:
            scene_description: 场景描述
            category: 素材分类过滤
            top_k: 返回数量

        Returns:
            匹配的素材列表
        """
        if not self.novel_id:
            return []

        vector_store = await self._get_vector_store()

        # 语义检索
        results = await vector_store.search_materials(
            novel_id=self.novel_id,
            query=scene_description,
            n_results=top_k * 2,
            category=category
        )

        # 格式化结果
        matched = []
        for result in results:
            material_id = result.get("metadata", {}).get("material_id")
            if material_id:
                material = self.db.query(Material).filter(
                    Material.id == material_id
                ).first()

                if material and self._check_usage_limit(material):
                    matched.append({
                        "id": material.id,
                        "title": material.title,
                        "content": material.content,
                        "category": material.category,
                        "tags": material.tags or [],
                        "score": 1 - result.get("distance", 0),
                        "usage_count": material.usage_count,
                        "remaining_uses": material.max_usage_limit - material.usage_count
                    })

        # 按相似度排序并限制数量
        matched.sort(key=lambda x: x["score"], reverse=True)
        return matched[:top_k]

    def _check_usage_limit(self, material: Material) -> bool:
        """检查素材是否还有使用次数"""
        return material.usage_count < material.max_usage_limit

    # =========================================================================
    # 素材推荐
    # =========================================================================

    async def get_material_suggestions(
        self,
        chapter_summary: str,
        beat_sheet: Optional[List[Dict]] = None,
        max_suggestions: int = 3
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        获取章节素材推荐

        Args:
            chapter_summary: 章节摘要
            beat_sheet: Beat Sheet
            max_suggestions: 每类最大数量

        Returns:
            按类别分组的素材推荐
        """
        result = {
            "description_materials": [],
            "emotion_materials": [],
            "golden_lines": [],
            "other_materials": []
        }

        # 描写类素材
        result["description_materials"] = await self.search_materials_for_scene(
            scene_description=chapter_summary,
            category=MaterialCategory.DESCRIPTION,
            top_k=max_suggestions
        )

        # 情感类素材
        result["emotion_materials"] = await self.search_materials_for_scene(
            scene_description=chapter_summary,
            category=MaterialCategory.EMOTION,
            top_k=max_suggestions
        )

        # 金句类素材
        result["golden_lines"] = await self.search_materials_for_scene(
            scene_description=chapter_summary,
            category=MaterialCategory.GOLDEN_LINE,
            top_k=max_suggestions
        )

        # 其他类素材（不分类别）
        result["other_materials"] = await self.search_materials_for_scene(
            scene_description=chapter_summary,
            category=None,
            top_k=max_suggestions
        )

        return result

    async def build_material_prompt_context(
        self,
        chapter_summary: str,
        max_suggestions: int = 3,
        max_tokens: int = 600
    ) -> str:
        """
        构建素材注入 Prompt

        Args:
            chapter_summary: 章节摘要
            max_suggestions: 最大素材数量
            max_tokens: 最大 Token 预算

        Returns:
            格式化的素材提示文本
        """
        suggestions = await self.get_material_suggestions(
            chapter_summary=chapter_summary,
            max_suggestions=max_suggestions
        )

        parts = []

        # 描写素材
        descriptions = suggestions.get("description_materials", [])
        if descriptions:
            parts.append("【描写素材】")
            for m in descriptions[:2]:
                parts.append(f"- {m['content'][:150]}")

        # 金句素材
        golden_lines = suggestions.get("golden_lines", [])
        if golden_lines:
            parts.append("\n【金句参考】")
            for m in golden_lines[:2]:
                parts.append(f"- {m['content'][:100]}")

        # 情感素材
        emotions = suggestions.get("emotion_materials", [])
        if emotions:
            parts.append("\n【情感表达】")
            for m in emotions[:2]:
                parts.append(f"- {m['content'][:100]}")

        return "\n".join(parts)

    # =========================================================================
    # 使用追踪
    # =========================================================================

    async def record_material_usage(
        self,
        material_id: str,
        chapter_id: str,
        chapter_number: int
    ) -> bool:
        """
        记录素材使用

        Args:
            material_id: 素材 ID
            chapter_id: 章节 ID
            chapter_number: 章节号

        Returns:
            是否成功
        """
        material = self.db.query(Material).filter(
            Material.id == material_id
        ).first()

        if not material:
            return False

        # 增加使用次数
        material.usage_count += 1

        # 记录使用章节
        used_in = material.used_in_chapters or []
        used_in.append({
            "chapter_id": chapter_id,
            "chapter_number": chapter_number,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        material.used_in_chapters = used_in

        self.db.commit()
        return True

    async def reset_usage_counts(self, novel_id: str):
        """重置素材使用次数（开始新写作周期）"""
        materials = self.db.query(Material).filter(
            Material.novel_id == novel_id
        ).all()

        for material in materials:
            material.usage_count = 0
            material.used_in_chapters = []

        self.db.commit()
        logger.info(f"Reset usage counts for {len(materials)} materials")

    # =========================================================================
    # Material Curator - 沉淀金句/意象
    # =========================================================================

    async def curate_from_chapter(
        self,
        chapter_id: str,
        chapter_number: int,
        chapter_content: str,
        user_id: str,
        curated_items: Optional[List[Dict]] = None
    ) -> List[Material]:
        """
        从章节内容中沉淀素材

        Args:
            chapter_id: 章节 ID
            chapter_number: 章节号
            chapter_content: 章节内容
            user_id: 用户 ID
            curated_items: 已提取的素材列表（由 LLM 提供）

        Returns:
            沉淀的素材列表
        """
        curated_materials = []

        # 如果没有提供 curated_items，使用简单的启发式方法提取
        if not curated_items:
            curated_items = self._extract_materials_heuristic(chapter_content)

        for item in curated_items:
            # 检查是否已存在相似素材
            existing = await self._find_similar_material(
                item.get("content", "")
            )

            if existing:
                # 更新质量评分
                existing.quality_score = min(10, existing.quality_score + 1)
                self.db.commit()
                continue

            # 创建新素材
            material = await self.create_material(
                content=item.get("content", ""),
                user_id=user_id,
                title=item.get("title"),
                category=item.get("category"),
                tags=item.get("tags", []),
                source=f"章节{chapter_number}自动沉淀",
                quality_score=6,
                auto_vectorize=True
            )

            curated_materials.append(material)

        if curated_materials:
            logger.info(f"Curated {len(curated_materials)} materials from chapter {chapter_number}")

        return curated_materials

    def _extract_materials_heuristic(self, content: str) -> List[Dict]:
        """启发式提取素材（简单实现）"""
        items = []

        # 按段落分割
        paragraphs = content.split("\n\n")

        for para in paragraphs:
            para = para.strip()
            if not para or len(para) < 20:
                continue

            # 提取比喻句（包含"像"、"如同"等）
            if any(word in para for word in ["像", "如同", "仿佛", "好似", "犹如"]):
                items.append({
                    "content": para,
                    "category": MaterialCategory.METAPHOR,
                    "tags": ["比喻", "自动提取"]
                })

            # 提取情感描写（包含情感词汇）
            elif any(word in para for word in ["心", "感", "情", "泪", "笑", "怒", "哀", "喜"]):
                if len(para) < 200:  # 短的情感描写更有价值
                    items.append({
                        "content": para,
                        "category": MaterialCategory.EMOTION,
                        "tags": ["情感", "自动提取"]
                    })

        return items[:5]  # 限制数量

    async def _find_similar_material(
        self,
        content: str,
        similarity_threshold: float = 0.85
    ) -> Optional[Material]:
        """查找相似素材"""
        if not self.novel_id:
            return None

        vector_store = await self._get_vector_store()

        results = await vector_store.search_materials(
            novel_id=self.novel_id,
            query=content,
            n_results=1
        )

        if results:
            distance = results[0].get("distance", 1)
            similarity = 1 - distance

            if similarity >= similarity_threshold:
                material_id = results[0].get("metadata", {}).get("material_id")
                if material_id:
                    return self.db.query(Material).filter(
                        Material.id == material_id
                    ).first()

        return None

    # =========================================================================
    # 自动提示机制
    # =========================================================================

    async def get_context_aware_suggestions(
        self,
        current_context: str,
        writing_mood: Optional[str] = None,
        max_suggestions: int = 2
    ) -> List[Dict[str, Any]]:
        """
        根据当前写作上下文获取素材提示

        Args:
            current_context: 当前写作上下文
            writing_mood: 当前情绪基调
            max_suggestions: 最大建议数量

        Returns:
            素材建议列表
        """
        # 构建查询
        query = current_context
        if writing_mood:
            query += f" {writing_mood}"

        # 检索素材
        materials = await self.search_materials_for_scene(
            scene_description=query,
            top_k=max_suggestions
        )

        return materials

    # =========================================================================
    # 统计与分析
    # =========================================================================

    async def get_material_stats(self) -> Dict[str, Any]:
        """获取素材库统计"""
        query = self.db.query(Material)

        if self.novel_id:
            query = query.filter(
                or_(
                    Material.novel_id == self.novel_id,
                    Material.novel_id == None
                )
            )

        materials = query.all()

        stats = {
            "total_count": len(materials),
            "active_count": sum(1 for m in materials if m.is_active),
            "by_category": {},
            "avg_quality": 0,
            "most_used": [],
            "unused": []
        }

        # 按分类统计
        for m in materials:
            cat = m.category or "未分类"
            stats["by_category"][cat] = stats["by_category"].get(cat, 0) + 1

        # 平均质量评分
        if materials:
            scores = [m.quality_score for m in materials if m.quality_score]
            stats["avg_quality"] = sum(scores) / len(scores) if scores else 0

        # 使用最多的素材
        sorted_by_usage = sorted(materials, key=lambda m: m.usage_count, reverse=True)
        stats["most_used"] = [{
            "id": m.id,
            "title": m.title,
            "usage_count": m.usage_count
        } for m in sorted_by_usage[:5] if m.usage_count > 0]

        # 未使用的素材
        stats["unused"] = [{
            "id": m.id,
            "title": m.title
        } for m in materials if m.usage_count == 0]

        return stats


# 便捷函数
async def get_material_library(
    db: Session,
    novel_id: Optional[str] = None
) -> MaterialLibraryService:
    """获取素材库服务实例"""
    return MaterialLibraryService(db, novel_id)