"""
Researcher Service - Researcher Agent 联网搜索

实现：
- Tavily Search API 集成
- 知识盲区检测触发机制
- 搜索关键词提取
- 网页正文提取
- 内容摘要与改写
- 自动入库流程
"""

import os
import logging
import asyncio
import httpx
from typing import Optional, List, Dict, Any
from datetime import datetime
import json

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class SearchResult:
    """搜索结果"""
    def __init__(
        self,
        title: str,
        url: str,
        content: str,
        score: float = 0.0
    ):
        self.title = title
        self.url = url
        self.content = content
        self.score = score

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "content": self.content,
            "score": self.score
        }


class KnowledgeGap:
    """知识盲区"""
    def __init__(
        self,
        gap_type: str,
        description: str,
        keywords: List[str],
        priority: int = 1
    ):
        self.gap_type = gap_type  # "fact", "technique", "material", "setting"
        self.description = description
        self.keywords = keywords
        self.priority = priority

    def to_dict(self) -> Dict[str, Any]:
        return {
            "gap_type": self.gap_type,
            "description": self.description,
            "keywords": self.keywords,
            "priority": self.priority
        }


class ResearcherService:
    """
    研究员服务

    提供联网搜索和自主学习能力
    """

    def __init__(self):
        self.settings = get_settings()
        self._client: Optional[httpx.AsyncClient] = None
        self._daily_request_count = 0
        self._daily_limit = 100
        self._cache: Dict[str, Any] = {}
        self._cache_ttl = 7 * 24 * 60 * 60  # 7天

    async def _get_client(self) -> httpx.AsyncClient:
        """获取 HTTP 客户端"""
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def close(self):
        """关闭客户端"""
        if self._client:
            await self._client.aclose()
            self._client = None

    # =========================================================================
    # 搜索功能
    # =========================================================================

    async def search(
        self,
        query: str,
        max_results: int = 5,
        search_depth: str = "basic"
    ) -> List[SearchResult]:
        """
        执行搜索

        Args:
            query: 搜索关键词
            max_results: 最大结果数
            search_depth: 搜索深度 ("basic" 或 "advanced")

        Returns:
            搜索结果列表
        """
        # 检查缓存
        cache_key = f"search:{query}"
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            if datetime.now().timestamp() - cached["timestamp"] < self._cache_ttl:
                return cached["results"]

        # 检查每日限制
        if self._daily_request_count >= self._daily_limit:
            logger.warning("Daily search limit reached")
            return []

        # 调用搜索 API
        results = await self._call_search_api(query, max_results, search_depth)

        # 更新计数
        self._daily_request_count += 1

        # 缓存结果
        self._cache[cache_key] = {
            "results": results,
            "timestamp": datetime.now().timestamp()
        }

        return results

    async def _call_search_api(
        self,
        query: str,
        max_results: int,
        search_depth: str
    ) -> List[SearchResult]:
        """调用搜索 API"""
        search_provider = self.settings.SEARCH_PROVIDER

        if search_provider == "tavily":
            return await self._search_with_tavily(query, max_results, search_depth)
        else:
            logger.warning(f"Unknown search provider: {search_provider}")
            return []

    async def _search_with_tavily(
        self,
        query: str,
        max_results: int,
        search_depth: str
    ) -> List[SearchResult]:
        """使用 Tavily API 搜索"""
        api_key = self.settings.TAVILY_API_KEY
        if not api_key:
            logger.warning("Tavily API key not configured")
            return []

        client = await self._get_client()

        try:
            response = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": query,
                    "max_results": max_results,
                    "search_depth": search_depth,
                    "include_raw_content": False
                }
            )

            if response.status_code != 200:
                logger.error(f"Tavily API error: {response.status_code}")
                return []

            data = response.json()
            results = []

            for item in data.get("results", []):
                results.append(SearchResult(
                    title=item.get("title", ""),
                    url=item.get("url", ""),
                    content=item.get("content", ""),
                    score=item.get("score", 0.0)
                ))

            return results

        except Exception as e:
            logger.error(f"Tavily search error: {e}")
            return []

    # =========================================================================
    # 知识盲区检测
    # =========================================================================

    async def detect_knowledge_gaps(
        self,
        context: str,
        content: str,
        db: Optional[Any] = None,
        user_id: Optional[str] = None
    ) -> List[KnowledgeGap]:
        """
        检测知识盲区

        Args:
            context: 写作上下文
            content: 当前内容
            db: 数据库会话
            user_id: 用户 ID

        Returns:
            检测到的知识盲区列表
        """
        gaps = []

        # 使用规则检测（简化实现）
        gaps.extend(self._detect_fact_gaps(content))
        gaps.extend(self._detect_technique_gaps(content))
        gaps.extend(self._detect_setting_gaps(content))

        # 可以调用 LLM 进行更智能的检测
        # if db and user_id:
        #     ai_gaps = await self._detect_gaps_with_llm(context, content, db, user_id)
        #     gaps.extend(ai_gaps)

        # 按优先级排序
        gaps.sort(key=lambda g: g.priority, reverse=True)

        return gaps

    def _detect_fact_gaps(self, content: str) -> List[KnowledgeGap]:
        """检测事实型知识盲区"""
        gaps = []

        # 专业术语检测
        professional_terms = [
            "法律", "医学", "金融", "军事", "历史",
            "科学", "技术", "地理", "文化"
        ]

        for term in professional_terms:
            if term in content:
                gaps.append(KnowledgeGap(
                    gap_type="fact",
                    description=f"内容涉及{term}专业知识",
                    keywords=[term, "专业", "知识"],
                    priority=2
                ))

        return gaps

    def _detect_technique_gaps(self, content: str) -> List[KnowledgeGap]:
        """检测写作技巧型知识盲区"""
        gaps = []

        # 技巧关键词
        technique_indicators = [
            "节奏", "悬念", "高潮", "转折", "伏笔",
            "冲突", "对话", "描写", "心理"
        ]

        for indicator in technique_indicators:
            if indicator in content and "不够" in content:
                gaps.append(KnowledgeGap(
                    gap_type="technique",
                    description=f"写作技巧问题：{indicator}不够",
                    keywords=[indicator, "写作技巧", "改进"],
                    priority=1
                ))

        return gaps

    def _detect_setting_gaps(self, content: str) -> List[KnowledgeGap]:
        """检测设定型知识盲区"""
        gaps = []

        # 设定关键词
        setting_indicators = [
            "世界观", "设定", "背景", "时代", "国家",
            "组织", "势力", "规则"
        ]

        for indicator in setting_indicators:
            if indicator in content and "不清楚" in content:
                gaps.append(KnowledgeGap(
                    gap_type="setting",
                    description=f"设定需要补充：{indicator}",
                    keywords=[indicator, "设定", "世界观"],
                    priority=2
                ))

        return gaps

    # =========================================================================
    # 内容处理
    # =========================================================================

    async def extract_keywords(
        self,
        text: str,
        max_keywords: int = 5
    ) -> List[str]:
        """
        提取搜索关键词

        Args:
            text: 输入文本
            max_keywords: 最大关键词数

        Returns:
            关键词列表
        """
        # 简化实现：使用关键词提取
        import re

        # 移除常见停用词
        stop_words = set(["的", "是", "在", "了", "和", "与", "或", "这", "那", "有", "不"])

        # 分词（简化版）
        words = re.findall(r'[\u4e00-\u9fa5]+', text)

        # 过滤和计数
        word_count = {}
        for word in words:
            if len(word) >= 2 and word not in stop_words:
                word_count[word] = word_count.get(word, 0) + 1

        # 排序取前 N 个
        sorted_words = sorted(word_count.items(), key=lambda x: x[1], reverse=True)
        keywords = [w[0] for w in sorted_words[:max_keywords]]

        return keywords

    async def summarize_content(
        self,
        content: str,
        max_length: int = 500,
        db: Optional[Any] = None,
        user_id: Optional[str] = None
    ) -> str:
        """
        摘要内容

        Args:
            content: 原始内容
            max_length: 最大长度
            db: 数据库会话
            user_id: 用户 ID

        Returns:
            摘要内容
        """
        if len(content) <= max_length:
            return content

        # 如果没有 LLM，使用简单的截断
        if not db or not user_id:
            return content[:max_length] + "..."

        # 使用 LLM 进行摘要
        try:
            from app.services.llm_service import llm_service

            response = await llm_service.generate_response(
                user_input=f"请将以下内容摘要为{max_length}字以内：\n\n{content}",
                system_prompt="你是一位专业的内容编辑，擅长提取关键信息。",
                db=db,
                user_id=user_id
            )

            return response[:max_length]

        except Exception as e:
            logger.error(f"Summarize error: {e}")
            return content[:max_length] + "..."

    async def rewrite_content(
        self,
        content: str,
        style: str = "网文",
        db: Optional[Any] = None,
        user_id: Optional[str] = None
    ) -> str:
        """
        改写内容

        确保不直接搬运原文

        Args:
            content: 原始内容
            style: 改写风格
            db: 数据库会话
            user_id: 用户 ID

        Returns:
            改写后的内容
        """
        if not db or not user_id:
            return content

        try:
            from app.services.llm_service import llm_service

            response = await llm_service.generate_response(
                user_input=f"请用{style}风格改写以下内容，保持原意但使用不同的表达方式：\n\n{content}",
                system_prompt="你是一位专业的网文作者，擅长用生动的语言改写内容。请确保改写后的内容与原文有显著差异。",
                db=db,
                user_id=user_id
            )

            return response

        except Exception as e:
            logger.error(f"Rewrite error: {e}")
            return content

    # =========================================================================
    # 知识入库
    # =========================================================================

    async def process_search_result(
        self,
        result: SearchResult,
        product_type: str,  # "technique", "material", "tip"
        novel_id: str,
        db: Any,
        user_id: str
    ) -> Dict[str, Any]:
        """
        处理搜索结果并入库

        Args:
            result: 搜索结果
            product_type: 产物类型
            novel_id: 小说 ID
            db: 数据库会话
            user_id: 用户 ID

        Returns:
            处理结果
        """
        # 摘要内容
        summary = await self.summarize_content(result.content, db=db, user_id=user_id)

        # 改写内容（确保不搬运原文）
        rewritten = await self.rewrite_content(summary, db=db, user_id=user_id)

        product = {
            "type": product_type,
            "source_url": result.url,
            "original_title": result.title,
            "summary": summary,
            "rewritten_content": rewritten,
            "novel_id": novel_id
        }

        # 根据类型入库
        if product_type == "technique":
            await self._save_as_technique(product, db, user_id)
        elif product_type == "material":
            await self._save_as_material(product, db, user_id)

        return product

    async def _save_as_technique(self, product: Dict, db: Any, user_id: str):
        """保存为技巧"""
        from app.services.technique_library import get_technique_library

        try:
            library = await get_technique_library(db, product["novel_id"])
            await library.create_technique(
                title=product["original_title"][:50],
                content=product["rewritten_content"],
                user_id=user_id,
                source=f"联网搜索: {product['source_url']}",
                auto_vectorize=True
            )
        except Exception as e:
            logger.error(f"Save technique error: {e}")

    async def _save_as_material(self, product: Dict, db: Any, user_id: str):
        """保存为素材"""
        from app.services.material_library import get_material_library

        try:
            library = await get_material_library(db, product["novel_id"])
            await library.create_material(
                content=product["rewritten_content"],
                user_id=user_id,
                source=f"联网搜索: {product['source_url']}",
                auto_vectorize=True
            )
        except Exception as e:
            logger.error(f"Save material error: {e}")

    # =========================================================================
    # 触发机制
    # =========================================================================

    async def check_and_research(
        self,
        trigger_type: str,  # "knowledge_gap", "user_request", "quality_issue"
        context: str,
        novel_id: str,
        db: Any,
        user_id: str
    ) -> Dict[str, Any]:
        """
        检查并执行研究

        Args:
            trigger_type: 触发类型
            context: 上下文
            novel_id: 小说 ID
            db: 数据库会话
            user_id: 用户 ID

        Returns:
            研究结果
        """
        result = {
            "triggered": False,
            "search_results": [],
            "products": []
        }

        if trigger_type == "knowledge_gap":
            # 检测知识盲区
            gaps = await self.detect_knowledge_gaps(context, context, db, user_id)

            if gaps:
                result["triggered"] = True

                # 对每个盲区进行搜索
                for gap in gaps[:3]:  # 最多处理 3 个
                    keywords = " ".join(gap.keywords)
                    search_results = await self.search(keywords)

                    result["search_results"].extend([r.to_dict() for r in search_results])

        elif trigger_type == "user_request":
            # 用户主动请求
            keywords = await self.extract_keywords(context)
            query = " ".join(keywords)
            search_results = await self.search(query)

            result["triggered"] = True
            result["search_results"] = [r.to_dict() for r in search_results]

        return result


# 全局实例
researcher = ResearcherService()


async def get_researcher() -> ResearcherService:
    """获取研究员服务实例"""
    return researcher