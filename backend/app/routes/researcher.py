"""
Researcher API Routes - Researcher Agent 联网搜索 API

提供：
- 搜索功能
- 知识盲区检测
- 内容摘要与改写
- 搜索结果入库
"""

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional, List, Dict, Any

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.services.researcher_service import get_researcher, ResearcherService
from pydantic import BaseModel


router = APIRouter(prefix="/researcher", tags=["researcher"])


# Request/Response Schemas
class SearchRequest(BaseModel):
    query: str
    max_results: int = 5
    search_depth: str = "basic"


class SearchResponse(BaseModel):
    results: List[Dict[str, Any]]
    total: int


class DetectGapsRequest(BaseModel):
    context: str
    content: str


class KnowledgeGapItem(BaseModel):
    gap_type: str
    description: str
    keywords: List[str]
    priority: int


class DetectGapsResponse(BaseModel):
    gaps: List[KnowledgeGapItem]


class SummarizeRequest(BaseModel):
    content: str
    max_length: int = 500


class RewriteRequest(BaseModel):
    content: str
    style: str = "网文"


class ProcessResultRequest(BaseModel):
    result_index: int
    product_type: str  # "technique" or "material"
    novel_id: str


class CheckAndResearchRequest(BaseModel):
    trigger_type: str  # "knowledge_gap", "user_request", "quality_issue"
    context: str
    novel_id: str


# =========================================================================
# 搜索 API
# =========================================================================

@router.post("/search", response_model=SearchResponse)
async def search(
    request: SearchRequest,
    current_user: User = Depends(get_current_user)
):
    """执行搜索"""
    researcher = await get_researcher()
    results = await researcher.search(
        query=request.query,
        max_results=request.max_results,
        search_depth=request.search_depth
    )
    return SearchResponse(
        results=[r.to_dict() for r in results],
        total=len(results)
    )


# =========================================================================
# 知识盲区检测 API
# =========================================================================

@router.post("/detect-gaps", response_model=DetectGapsResponse)
async def detect_knowledge_gaps(
    request: DetectGapsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """检测知识盲区"""
    researcher = await get_researcher()
    gaps = await researcher.detect_knowledge_gaps(
        context=request.context,
        content=request.content,
        db=db,
        user_id=str(current_user.id)
    )
    return DetectGapsResponse(
        gaps=[KnowledgeGapItem(**g.to_dict()) for g in gaps]
    )


# =========================================================================
# 关键词提取 API
# =========================================================================

class ExtractKeywordsRequest(BaseModel):
    text: str
    max_keywords: int = 5


class ExtractKeywordsResponse(BaseModel):
    keywords: List[str]


@router.post("/extract-keywords", response_model=ExtractKeywordsResponse)
async def extract_keywords(
    request: ExtractKeywordsRequest,
    current_user: User = Depends(get_current_user)
):
    """提取关键词"""
    researcher = await get_researcher()
    keywords = await researcher.extract_keywords(
        text=request.text,
        max_keywords=request.max_keywords
    )
    return ExtractKeywordsResponse(keywords=keywords)


# =========================================================================
# 内容处理 API
# =========================================================================

class SummarizeResponse(BaseModel):
    summary: str


@router.post("/summarize", response_model=SummarizeResponse)
async def summarize_content(
    request: SummarizeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """摘要内容"""
    researcher = await get_researcher()
    summary = await researcher.summarize_content(
        content=request.content,
        max_length=request.max_length,
        db=db,
        user_id=str(current_user.id)
    )
    return SummarizeResponse(summary=summary)


class RewriteResponse(BaseModel):
    rewritten: str


@router.post("/rewrite", response_model=RewriteResponse)
async def rewrite_content(
    request: RewriteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """改写内容"""
    researcher = await get_researcher()
    rewritten = await researcher.rewrite_content(
        content=request.content,
        style=request.style,
        db=db,
        user_id=str(current_user.id)
    )
    return RewriteResponse(rewritten=rewritten)


# =========================================================================
# 检查并研究 API
# =========================================================================

class CheckAndResearchResponse(BaseModel):
    triggered: bool
    search_results: List[Dict[str, Any]]
    products: List[Dict[str, Any]]


@router.post("/check-and-research", response_model=CheckAndResearchResponse)
async def check_and_research(
    request: CheckAndResearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """检查并执行研究"""
    researcher = await get_researcher()
    result = await researcher.check_and_research(
        trigger_type=request.trigger_type,
        context=request.context,
        novel_id=request.novel_id,
        db=db,
        user_id=str(current_user.id)
    )
    return CheckAndResearchResponse(**result)