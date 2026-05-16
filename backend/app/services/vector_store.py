"""
Vector Store Service - ChromaDB 向量数据库服务

实现六大向量集合：
- chapter_summaries: 章节摘要
- plot_threads: 伏笔条目
- techniques: 技巧条目
- materials: 素材片段
- character_profiles: 角色档案
- world_settings: 世界观条目
"""

import os
import logging
import asyncio
from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path
from datetime import datetime

from chromadb import Client as ChromaClient
from chromadb.config import Settings as ChromaSettings
from chromadb.utils import embedding_functions

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# 向量集合名称
COLLECTION_CHAPTER_SUMMARIES = "chapter_summaries"
COLLECTION_PLOT_THREADS = "plot_threads"
COLLECTION_TECHNIQUES = "techniques"
COLLECTION_MATERIALS = "materials"
COLLECTION_CHARACTER_PROFILES = "character_profiles"
COLLECTION_WORLD_SETTINGS = "world_settings"

# 所有集合名称
ALL_COLLECTIONS = [
    COLLECTION_CHAPTER_SUMMARIES,
    COLLECTION_PLOT_THREADS,
    COLLECTION_TECHNIQUES,
    COLLECTION_MATERIALS,
    COLLECTION_CHARACTER_PROFILES,
    COLLECTION_WORLD_SETTINGS,
]


class EmbeddingModel:
    """
    Embedding 模型封装

    支持本地模型 (sentence-transformers) 或远程 API
    """

    def __init__(self, model_name: str = "BAAI/bge-large-zh-v1.5"):
        self.model_name = model_name
        self._embedding_function = None
        self._initialized = False

    def _lazy_init(self):
        """延迟初始化"""
        if self._initialized:
            return

        try:
            # 优先使用 sentence-transformers
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
            self._initialized = True
            logger.info(f"Loaded embedding model: {self.model_name}")
        except ImportError:
            # 回退到 ChromaDB 默认
            logger.warning("sentence-transformers not available, using default embedding")
            self._model = None
            self._initialized = True

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """将文档列表转换为向量"""
        self._lazy_init()

        if self._model is not None:
            embeddings = self._model.encode(texts, normalize_embeddings=True)
            return embeddings.tolist()
        else:
            # 使用简单的哈希向量作为后备
            import hashlib
            import numpy as np
            embeddings = []
            for text in texts:
                h = hashlib.md5(text.encode()).hexdigest()
                vec = np.array([float(int(h[i:i+2], 16)) / 255.0 for i in range(0, 64, 2)])
                vec = vec / np.linalg.norm(vec)
                embeddings.append(vec.tolist())
            return embeddings

    def embed_query(self, text: str) -> List[float]:
        """将查询文本转换为向量"""
        return self.embed_documents([text])[0]


class VectorStoreService:
    """
    向量存储服务

    提供：
    - 向量入库
    - 语义检索
    - 按 novel_id 隔离
    """

    _instance = None
    _lock = asyncio.Lock()

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self._client: Optional[ChromaClient] = None
        self._collections: Dict[str, Any] = {}
        self._embedding_model: Optional[EmbeddingModel] = None
        self._persist_dir: Optional[str] = None

    @classmethod
    def reset_instance(cls):
        """重置单例实例（用于测试）"""
        cls._instance = None

    async def initialize(self):
        """初始化向量存储"""
        async with self._lock:
            if self._initialized:
                return

            settings = get_settings()

            # 设置持久化目录
            if settings.IS_DESKTOP:
                db_path = settings.DESKTOP_DB_PATH
                self._persist_dir = os.path.join(os.path.dirname(db_path), "chroma_data")
            else:
                self._persist_dir = os.getenv("CHROMA_PERSIST_DIR", "./data/chroma")

            # 确保目录存在
            Path(self._persist_dir).mkdir(parents=True, exist_ok=True)

            logger.info(f"Initializing ChromaDB at: {self._persist_dir}")

            # 初始化 ChromaDB 客户端
            self._client = ChromaClient(ChromaSettings(
                persist_directory=self._persist_dir,
                anonymized_telemetry=False
            ))

            # 初始化 Embedding 模型
            model_name = os.getenv("EMBEDDING_MODEL", "BAAI/bge-large-zh-v1.5")
            self._embedding_model = EmbeddingModel(model_name)

            # 创建/获取集合
            for collection_name in ALL_COLLECTIONS:
                self._collections[collection_name] = self._client.get_or_create_collection(
                    name=collection_name,
                    metadata={"hnsw:space": "cosine"}
                )
                logger.info(f"Collection ready: {collection_name}")

            self._initialized = True
            logger.info("VectorStoreService initialized successfully")

    async def _ensure_initialized(self):
        """确保已初始化"""
        if not self._initialized:
            await self.initialize()

    def _get_collection(self, collection_name: str):
        """获取集合"""
        if collection_name not in self._collections:
            raise ValueError(f"Unknown collection: {collection_name}")
        return self._collections[collection_name]

    def _make_id(self, novel_id: str, item_id: str) -> str:
        """生成唯一 ID（包含 novel_id 前缀）"""
        return f"{novel_id}:{item_id}"

    # =========================================================================
    # 向量入库方法
    # =========================================================================

    async def add_chapter_summary(
        self,
        novel_id: str,
        chapter_id: str,
        chapter_number: int,
        title: str,
        summary: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        添加章节摘要到向量库
        """
        await self._ensure_initialized()

        collection = self._get_collection(COLLECTION_CHAPTER_SUMMARIES)
        doc_id = self._make_id(novel_id, chapter_id)

        # 构建文档内容
        document = f"第{chapter_number}章：{title}\n{summary}"

        # 构建元数据
        meta = {
            "novel_id": novel_id,
            "chapter_id": chapter_id,
            "chapter_number": chapter_number,
            "title": title,
            "created_at": datetime.now().isoformat()
        }
        if metadata:
            meta.update(metadata)

        # 生成向量
        embeddings = self._embedding_model.embed_documents([document])

        # 入库
        collection.upsert(
            ids=[doc_id],
            documents=[document],
            embeddings=embeddings,
            metadatas=[meta]
        )

        logger.debug(f"Added chapter summary: {doc_id}")
        return True

    async def add_plot_thread(
        self,
        novel_id: str,
        thread_id: str,
        title: str,
        description: str,
        status: str,
        importance: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        添加伏笔条目到向量库
        """
        await self._ensure_initialized()

        collection = self._get_collection(COLLECTION_PLOT_THREADS)
        doc_id = self._make_id(novel_id, thread_id)

        # 构建文档内容
        document = f"伏笔：{title}\n{description}"

        # 构建元数据
        meta = {
            "novel_id": novel_id,
            "thread_id": thread_id,
            "status": status,
            "importance": importance,
            "created_at": datetime.now().isoformat()
        }
        if metadata:
            meta.update(metadata)

        # 生成向量
        embeddings = self._embedding_model.embed_documents([document])

        # 入库
        collection.upsert(
            ids=[doc_id],
            documents=[document],
            embeddings=embeddings,
            metadatas=[meta]
        )

        logger.debug(f"Added plot thread: {doc_id}")
        return True

    async def add_technique(
        self,
        novel_id: str,
        technique_id: str,
        name: str,
        description: str,
        tags: List[str],
        applicable_scenarios: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        添加技巧条目到向量库
        """
        await self._ensure_initialized()

        collection = self._get_collection(COLLECTION_TECHNIQUES)
        doc_id = self._make_id(novel_id, technique_id)

        # 构建文档内容
        document = f"技巧：{name}\n{description}\n适用场景：{applicable_scenarios}"

        # 构建元数据
        meta = {
            "novel_id": novel_id,
            "technique_id": technique_id,
            "tags": ",".join(tags),
            "created_at": datetime.now().isoformat()
        }
        if metadata:
            meta.update(metadata)

        # 生成向量
        embeddings = self._embedding_model.embed_documents([document])

        # 入库
        collection.upsert(
            ids=[doc_id],
            documents=[document],
            embeddings=embeddings,
            metadatas=[meta]
        )

        logger.debug(f"Added technique: {doc_id}")
        return True

    async def add_material(
        self,
        novel_id: str,
        material_id: str,
        content: str,
        category: str,
        tags: List[str],
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        添加素材片段到向量库
        """
        await self._ensure_initialized()

        collection = self._get_collection(COLLECTION_MATERIALS)
        doc_id = self._make_id(novel_id, material_id)

        # 构建元数据
        meta = {
            "novel_id": novel_id,
            "material_id": material_id,
            "category": category,
            "tags": ",".join(tags),
            "created_at": datetime.now().isoformat()
        }
        if metadata:
            meta.update(metadata)

        # 生成向量
        embeddings = self._embedding_model.embed_documents([content])

        # 入库
        collection.upsert(
            ids=[doc_id],
            documents=[content],
            embeddings=embeddings,
            metadatas=[meta]
        )

        logger.debug(f"Added material: {doc_id}")
        return True

    async def add_character_profile(
        self,
        novel_id: str,
        character_id: str,
        name: str,
        role: str,
        description: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        添加角色档案到向量库
        """
        await self._ensure_initialized()

        collection = self._get_collection(COLLECTION_CHARACTER_PROFILES)
        doc_id = self._make_id(novel_id, character_id)

        # 构建文档内容
        document = f"角色：{name}（{role}）\n{description}"

        # 构建元数据
        meta = {
            "novel_id": novel_id,
            "character_id": character_id,
            "name": name,
            "role": role,
            "created_at": datetime.now().isoformat()
        }
        if metadata:
            meta.update(metadata)

        # 生成向量
        embeddings = self._embedding_model.embed_documents([document])

        # 入库
        collection.upsert(
            ids=[doc_id],
            documents=[document],
            embeddings=embeddings,
            metadatas=[meta]
        )

        logger.debug(f"Added character profile: {doc_id}")
        return True

    async def add_world_setting(
        self,
        novel_id: str,
        entry_id: str,
        title: str,
        content: str,
        category: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        添加世界观条目到向量库
        """
        await self._ensure_initialized()

        collection = self._get_collection(COLLECTION_WORLD_SETTINGS)
        doc_id = self._make_id(novel_id, entry_id)

        # 构建文档内容
        document = f"{title}\n{content}"

        # 构建元数据
        meta = {
            "novel_id": novel_id,
            "entry_id": entry_id,
            "category": category,
            "created_at": datetime.now().isoformat()
        }
        if metadata:
            meta.update(metadata)

        # 生成向量
        embeddings = self._embedding_model.embed_documents([document])

        # 入库
        collection.upsert(
            ids=[doc_id],
            documents=[document],
            embeddings=embeddings,
            metadatas=[meta]
        )

        logger.debug(f"Added world setting: {doc_id}")
        return True

    # =========================================================================
    # 语义检索方法
    # =========================================================================

    async def search(
        self,
        collection_name: str,
        novel_id: str,
        query: str,
        n_results: int = 5,
        where: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        语义检索

        Args:
            collection_name: 集合名称
            novel_id: 小说 ID（用于隔离）
            query: 查询文本
            n_results: 返回结果数量
            where: 额外过滤条件

        Returns:
            检索结果列表
        """
        await self._ensure_initialized()

        collection = self._get_collection(collection_name)

        # 构建过滤条件
        filter_dict = {"novel_id": novel_id}
        if where:
            filter_dict.update(where)

        # 生成查询向量
        query_embedding = self._embedding_model.embed_query(query)

        # 执行检索
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=filter_dict,
            include=["documents", "metadatas", "distances"]
        )

        # 格式化结果
        formatted_results = []
        if results and results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                formatted_results.append({
                    "id": doc_id,
                    "document": results["documents"][0][i] if results["documents"] else "",
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0
                })

        return formatted_results

    async def search_chapter_summaries(
        self,
        novel_id: str,
        query: str,
        n_results: int = 5
    ) -> List[Dict[str, Any]]:
        """检索章节摘要"""
        return await self.search(COLLECTION_CHAPTER_SUMMARIES, novel_id, query, n_results)

    async def search_plot_threads(
        self,
        novel_id: str,
        query: str,
        n_results: int = 5,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """检索伏笔条目"""
        where = {"status": status} if status else None
        return await self.search(COLLECTION_PLOT_THREADS, novel_id, query, n_results, where)

    async def search_techniques(
        self,
        novel_id: str,
        query: str,
        n_results: int = 5,
        tags: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """检索技巧条目"""
        where = None
        if tags:
            where = {"tags": {"$contains": tags[0]}}  # ChromaDB 标签过滤
        return await self.search(COLLECTION_TECHNIQUES, novel_id, query, n_results, where)

    async def search_materials(
        self,
        novel_id: str,
        query: str,
        n_results: int = 5,
        category: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """检索素材片段"""
        where = {"category": category} if category else None
        return await self.search(COLLECTION_MATERIALS, novel_id, query, n_results, where)

    async def search_characters(
        self,
        novel_id: str,
        query: str,
        n_results: int = 5,
        role: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """检索角色档案"""
        where = {"role": role} if role else None
        return await self.search(COLLECTION_CHARACTER_PROFILES, novel_id, query, n_results, where)

    async def search_world_settings(
        self,
        novel_id: str,
        query: str,
        n_results: int = 5,
        category: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """检索世界观条目"""
        where = {"category": category} if category else None
        return await self.search(COLLECTION_WORLD_SETTINGS, novel_id, query, n_results, where)

    # =========================================================================
    # 删除方法
    # =========================================================================

    async def delete_by_novel(self, novel_id: str):
        """删除小说相关的所有向量"""
        await self._ensure_initialized()

        for collection_name in ALL_COLLECTIONS:
            collection = self._get_collection(collection_name)

            # 查询该小说的所有文档
            results = collection.get(
                where={"novel_id": novel_id}
            )

            if results and results["ids"]:
                collection.delete(ids=results["ids"])
                logger.info(f"Deleted {len(results['ids'])} vectors from {collection_name} for novel {novel_id}")

    async def delete_item(
        self,
        collection_name: str,
        novel_id: str,
        item_id: str
    ):
        """删除单个条目"""
        await self._ensure_initialized()

        collection = self._get_collection(collection_name)
        doc_id = self._make_id(novel_id, item_id)

        try:
            collection.delete(ids=[doc_id])
            logger.debug(f"Deleted: {doc_id}")
        except Exception as e:
            logger.warning(f"Failed to delete {doc_id}: {e}")

    # =========================================================================
    # 统计方法
    # =========================================================================

    async def get_stats(self, novel_id: Optional[str] = None) -> Dict[str, int]:
        """获取向量库统计"""
        await self._ensure_initialized()

        stats = {}
        for collection_name in ALL_COLLECTIONS:
            collection = self._get_collection(collection_name)

            if novel_id:
                # 统计特定小说的向量数
                results = collection.get(where={"novel_id": novel_id})
                count = len(results["ids"]) if results and results["ids"] else 0
            else:
                # 统计所有向量数
                count = collection.count()

            stats[collection_name] = count

        return stats


# 全局实例
vector_store = VectorStoreService()


async def get_vector_store() -> VectorStoreService:
    """获取向量存储实例"""
    await vector_store._ensure_initialized()
    return vector_store