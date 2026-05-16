"""
RAG Service - 双通道检索系统

实现三通道检索：
1. SQL 精确查询通道 - 角色/设定/伏笔等结构化数据
2. 语义检索通道 - ChromaDB 向量检索 + Rerank
3. 滑动窗口通道 - 前 N 章全文 + 当前章节上下文
"""

import os
import logging
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime
from copy import deepcopy

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from app.models.novel import Novel
from app.models.character import Character
from app.models.chapter import Chapter
from app.models.volume import Volume
from app.models.world import WorldCategory, WorldEntry
from app.models.memory import PlotThreadV2
from app.services.vector_store import get_vector_store, VectorStoreService

logger = logging.getLogger(__name__)

# Token 预算配置
DEFAULT_TOKEN_BUDGET = 4000  # 总 Token 预算
CHARACTER_BUDGET_RATIO = 0.25  # 角色信息占比
WORLD_BUDGET_RATIO = 0.20  # 世界观占比
PLOT_BUDGET_RATIO = 0.15  # 伏笔占比
TECHNIQUE_BUDGET_RATIO = 0.15  # 技巧占比
MATERIAL_BUDGET_RATIO = 0.10  # 素材占比
CHAPTER_SUMMARY_BUDGET_RATIO = 0.15  # 章节摘要占比


class RAGService:
    """
    RAG 检索服务

    提供多通道检索和上下文构建能力
    """

    def __init__(self, db: Session, novel_id: str):
        self.db = db
        self.novel_id = novel_id
        self._vector_store: Optional[VectorStoreService] = None

    async def _get_vector_store(self) -> VectorStoreService:
        """获取向量存储实例"""
        if self._vector_store is None:
            self._vector_store = await get_vector_store()
        return self._vector_store

    # =========================================================================
    # 通道 1: SQL 精确查询
    # =========================================================================

    async def sql_query_characters(
        self,
        character_ids: Optional[List[str]] = None,
        roles: Optional[List[str]] = None,
        names: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        SQL 精确查询角色

        Args:
            character_ids: 角色 ID 列表
            roles: 角色类型列表 (主角, 配角, 反派等)
            names: 角色名称列表

        Returns:
            角色信息列表
        """
        query = self.db.query(Character).filter(
            Character.novel_id == self.novel_id
        )

        filters = []
        if character_ids:
            filters.append(Character.id.in_(character_ids))
        if roles:
            filters.append(Character.role.in_(roles))
        if names:
            filters.append(Character.name.in_(names))

        if filters:
            query = query.filter(or_(*filters))

        characters = query.all()

        return [{
            "id": c.id,
            "name": c.name,
            "role": c.role,
            "gender": c.gender,
            "initial_age": c.initial_age,
            "current_age": c.current_age,
            "faction": c.faction,
            "description": c.description or "",
            "aliases": c.aliases or []
        } for c in characters]

    async def sql_query_plot_threads(
        self,
        statuses: Optional[List[str]] = None,
        importance: Optional[str] = None,
        thread_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        SQL 精确查询伏笔

        Args:
            statuses: 状态列表 (open, strengthen, payoff, closed, retcon)
            importance: 重要性 (high, medium, low)
            thread_ids: 伏笔 ID 列表

        Returns:
            伏笔信息列表
        """
        query = self.db.query(PlotThreadV2).filter(
            PlotThreadV2.novel_id == self.novel_id
        )

        if statuses:
            query = query.filter(PlotThreadV2.status.in_(statuses))
        if importance:
            query = query.filter(PlotThreadV2.importance == importance)
        if thread_ids:
            query = query.filter(PlotThreadV2.id.in_(thread_ids))

        threads = query.all()

        return [{
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "status": t.status,
            "importance": t.importance,
            "created_chapter_number": t.created_chapter_number,
            "target_chapter_number": t.target_chapter_number,
            "resolved_chapter_number": t.resolved_chapter_number,
            "status_history": t.status_history or []
        } for t in threads]

    async def sql_query_world_settings(
        self,
        category_names: Optional[List[str]] = None,
        entry_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        SQL 精确查询世界观设定

        Args:
            category_names: 分类名称列表
            entry_ids: 条目 ID 列表

        Returns:
            世界观条目列表
        """
        # 先获取小说的所有分类
        categories = self.db.query(WorldCategory).filter(
            WorldCategory.novel_id == self.novel_id
        ).all()

        category_map = {c.id: c.name for c in categories}

        # 构建条目查询
        query = self.db.query(WorldEntry).filter(
            WorldEntry.category_id.in_(category_map.keys())
        )

        if entry_ids:
            query = query.filter(WorldEntry.id.in_(entry_ids))

        entries = query.all()

        # 过滤分类
        if category_names:
            entries = [e for e in entries if category_map.get(e.category_id) in category_names]

        return [{
            "id": e.id,
            "title": e.title,
            "content": e.content,
            "category": category_map.get(e.category_id, "未分类"),
            "tags": e.tags or []
        } for e in entries]

    async def sql_query_canon(self) -> Dict[str, Any]:
        """
        获取完整的 Canon 设定（权威静态记忆）

        Returns:
            Canon 数据包
        """
        # 获取小说基本信息
        novel = self.db.query(Novel).filter(Novel.id == self.novel_id).first()
        if not novel:
            return {}

        # 获取所有角色
        characters = await self.sql_query_characters()

        # 获取所有世界观设定
        world_settings = await self.sql_query_world_settings()

        # 获取 open 状态的伏笔
        open_threads = await self.sql_query_plot_threads(statuses=["open", "strengthen"])

        return {
            "novel": {
                "id": novel.id,
                "title": novel.title,
                "synopsis": novel.synopsis,
                "genres": novel.genres or [],
                "expected_word_count": novel.expected_word_count,
                "outline": novel.outline.text if novel.outline else None
            },
            "characters": characters,
            "world_settings": world_settings,
            "open_plot_threads": open_threads
        }

    # =========================================================================
    # 通道 2: 语义检索
    # =========================================================================

    async def semantic_search(
        self,
        query: str,
        collections: Optional[List[str]] = None,
        n_results_per_collection: int = 3
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        多集合语义检索

        Args:
            query: 查询文本
            collections: 要搜索的集合列表，默认全部
            n_results_per_collection: 每个集合返回的结果数

        Returns:
            按集合分组的检索结果
        """
        vector_store = await self._get_vector_store()

        if collections is None:
            collections = [
                "chapter_summaries",
                "plot_threads",
                "techniques",
                "materials",
                "character_profiles",
                "world_settings"
            ]

        results = {}

        for collection in collections:
            try:
                search_results = await vector_store.search(
                    collection_name=collection,
                    novel_id=self.novel_id,
                    query=query,
                    n_results=n_results_per_collection
                )
                results[collection] = search_results
            except Exception as e:
                logger.warning(f"Failed to search {collection}: {e}")
                results[collection] = []

        return results

    async def semantic_search_with_rerank(
        self,
        query: str,
        collection: str,
        n_results: int = 10,
        final_count: int = 3
    ) -> List[Dict[str, Any]]:
        """
        语义检索 + Rerank 重排序

        Args:
            query: 查询文本
            collection: 集合名称
            n_results: 初始检索数量
            final_count: 最终返回数量

        Returns:
            重排序后的结果
        """
        vector_store = await self._get_vector_store()

        # 初始检索
        results = await vector_store.search(
            collection_name=collection,
            novel_id=self.novel_id,
            query=query,
            n_results=n_results
        )

        if len(results) <= final_count:
            return results

        # 简单 Rerank：基于距离排序
        # 距离越小越相似
        results.sort(key=lambda x: x.get("distance", 1.0))

        return results[:final_count]

    # =========================================================================
    # 通道 3: 滑动窗口
    # =========================================================================

    async def get_sliding_window(
        self,
        current_chapter_number: int,
        window_size: int = 3,
        include_current: bool = False
    ) -> List[Dict[str, Any]]:
        """
        获取滑动窗口上下文

        Args:
            current_chapter_number: 当前章节号
            window_size: 窗口大小（前 N 章）
            include_current: 是否包含当前章节

        Returns:
            章节内容列表
        """
        # 获取该小说的所有卷
        volumes = self.db.query(Volume).filter(
            Volume.novel_id == self.novel_id
        ).all()

        volume_ids = [v.id for v in volumes]

        if not volume_ids:
            return []

        # 获取所有章节并排序
        all_chapters = self.db.query(Chapter).filter(
            Chapter.volume_id.in_(volume_ids)
        ).order_by(Chapter.order).all()

        # 构建章节号映射
        chapter_map = {i + 1: ch for i, ch in enumerate(all_chapters)}

        # 获取窗口内的章节
        result = []
        start = max(1, current_chapter_number - window_size)
        end = current_chapter_number if not include_current else current_chapter_number + 1

        for num in range(start, end):
            if num in chapter_map:
                ch = chapter_map[num]
                result.append({
                    "chapter_number": num,
                    "title": ch.title,
                    "content": ch.content,
                    "summary": ch.summary,
                    "word_count": ch.word_count
                })

        return result

    async def get_previous_chapters_summary(
        self,
        current_chapter_number: int,
        count: int = 3
    ) -> str:
        """
        获取前 N 章的摘要文本

        Args:
            current_chapter_number: 当前章节号
            count: 章节数量

        Returns:
            摘要文本
        """
        chapters = await self.get_sliding_window(
            current_chapter_number,
            window_size=count,
            include_current=False
        )

        if not chapters:
            return ""

        summaries = []
        for ch in chapters:
            summary = ch.get("summary") or ch.get("content", "")[:500]
            summaries.append(f"第{ch['chapter_number']}章《{ch['title']}》: {summary}")

        return "\n\n".join(summaries)

    # =========================================================================
    # 上下文构建器
    # =========================================================================

    async def build_context(
        self,
        query: str,
        current_chapter_number: Optional[int] = None,
        token_budget: int = DEFAULT_TOKEN_BUDGET,
        include_channels: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        构建完整的 RAG 上下文

        Args:
            query: 用户查询/写作需求
            current_chapter_number: 当前章节号
            token_budget: Token 预算
            include_channels: 包含的通道列表

        Returns:
            上下文包
        """
        if include_channels is None:
            include_channels = ["sql", "semantic", "window"]

        context = {
            "query": query,
            "novel_id": self.novel_id,
            "timestamp": datetime.now().isoformat()
        }

        # 通道 1: SQL 精确查询
        if "sql" in include_channels:
            context["canon"] = await self.sql_query_canon()

        # 通道 2: 语义检索
        if "semantic" in include_channels:
            context["semantic_results"] = await self.semantic_search(query)

        # 通道 3: 滑动窗口
        if "window" in include_channels and current_chapter_number:
            context["previous_chapters"] = await self.get_sliding_window(
                current_chapter_number,
                window_size=3,
                include_current=False
            )
            context["previous_chapters_summary"] = await self.get_previous_chapters_summary(
                current_chapter_number,
                count=3
            )

        return context

    async def build_prompt_context(
        self,
        query: str,
        current_chapter_number: Optional[int] = None,
        max_tokens: int = DEFAULT_TOKEN_BUDGET
    ) -> str:
        """
        构建 Prompt 注入上下文

        将检索结果格式化为可直接注入 Prompt 的文本

        Args:
            query: 用户查询
            current_chapter_number: 当前章节号
            max_tokens: 最大 Token 数

        Returns:
            格式化的上下文文本
        """
        context = await self.build_context(
            query,
            current_chapter_number,
            token_budget=max_tokens
        )

        parts = []

        # 角色信息
        canon = context.get("canon", {})
        characters = canon.get("characters", [])
        if characters:
            char_texts = []
            for c in characters[:5]:  # 最多5个角色
                char_texts.append(f"- {c['name']}（{c['role']}）: {c['description'][:200]}")
            parts.append("【角色信息】\n" + "\n".join(char_texts))

        # 世界观设定
        world_settings = canon.get("world_settings", [])
        if world_settings:
            world_texts = []
            for w in world_settings[:3]:  # 最多3条设定
                world_texts.append(f"- {w['title']}: {w['content'][:200]}")
            parts.append("【世界观设定】\n" + "\n".join(world_texts))

        # 未回收伏笔
        open_threads = canon.get("open_plot_threads", [])
        if open_threads:
            thread_texts = []
            for t in open_threads[:3]:  # 最多3个伏笔
                thread_texts.append(f"- {t['title']}: {t['description'][:150]}")
            parts.append("【待处理伏笔】\n" + "\n".join(thread_texts))

        # 前章摘要
        prev_summary = context.get("previous_chapters_summary", "")
        if prev_summary:
            parts.append("【前章回顾】\n" + prev_summary)

        # 语义检索结果
        semantic = context.get("semantic_results", {})
        techniques = semantic.get("techniques", [])
        if techniques:
            tech_texts = []
            for t in techniques[:2]:  # 最多2条技巧
                doc = t.get("document", "")[:200]
                tech_texts.append(f"- {doc}")
            parts.append("【相关技巧】\n" + "\n".join(tech_texts))

        materials = semantic.get("materials", [])
        if materials:
            mat_texts = []
            for m in materials[:2]:  # 最多2条素材
                doc = m.get("document", "")[:200]
                mat_texts.append(f"- {doc}")
            parts.append("【相关素材】\n" + "\n".join(mat_texts))

        return "\n\n".join(parts)


class ContextBuilder:
    """
    上下文构建器

    负责将检索结果组装成适合 LLM 输入的格式
    """

    def __init__(self, rag_service: RAGService):
        self.rag = rag_service

    async def build_for_writer(
        self,
        chapter_number: int,
        beat_sheet: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        为 Writer 构建上下文

        Args:
            chapter_number: 章节号
            beat_sheet: Beat Sheet

        Returns:
            Writer 上下文
        """
        # 获取 Canon
        canon = await self.rag.sql_query_canon()

        # 获取滑动窗口
        prev_chapters = await self.rag.get_sliding_window(
            chapter_number,
            window_size=3,
            include_current=False
        )

        # 获取需要处理的伏笔
        open_threads = await self.rag.sql_query_plot_threads(
            statuses=["open", "strengthen"]
        )

        # 构建上下文
        return {
            "chapter_number": chapter_number,
            "novel": canon.get("novel", {}),
            "characters": canon.get("characters", []),
            "world_settings": canon.get("world_settings", []),
            "open_plot_threads": open_threads,
            "previous_chapters": prev_chapters,
            "beat_sheet": beat_sheet or []
        }

    async def build_for_reviewer(
        self,
        chapter_number: int,
        chapter_content: str
    ) -> Dict[str, Any]:
        """
        为 Reviewer 构建上下文

        Args:
            chapter_number: 章节号
            chapter_content: 章节内容

        Returns:
            Reviewer 上下文
        """
        # 获取 Canon
        canon = await self.rag.sql_query_canon()

        # 获取伏笔检查清单
        open_threads = await self.rag.sql_query_plot_threads(
            statuses=["open", "strengthen"]
        )

        # 获取角色一致性检查点
        characters = canon.get("characters", [])

        return {
            "chapter_number": chapter_number,
            "chapter_content": chapter_content,
            "characters": characters,
            "open_plot_threads": open_threads,
            "world_settings": canon.get("world_settings", [])
        }


# 便捷函数
async def get_rag_service(db: Session, novel_id: str) -> RAGService:
    """获取 RAG 服务实例"""
    return RAGService(db, novel_id)


async def build_context_for_query(
    db: Session,
    novel_id: str,
    query: str,
    chapter_number: Optional[int] = None
) -> str:
    """快速构建上下文"""
    rag = RAGService(db, novel_id)
    return await rag.build_prompt_context(query, chapter_number)