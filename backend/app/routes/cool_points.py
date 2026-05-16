"""
Cool Point API Routes - 爽点节奏体系 API

提供：
- 爽点模板管理
- 书级爽点规划
- 卷级爽点规划
- 章级爽点规划
- 场景爽点标注
- 节奏校验
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional, List, Dict, Any

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.services.cool_point_service import CoolPointService, get_cool_point_service
from app.models.cool_point import CoolPointType, CoolPointRhythm, CoolPointIntensity
from pydantic import BaseModel


router = APIRouter(prefix="/cool-points", tags=["cool-points"])


# Request/Response Schemas
class CreateTemplateRequest(BaseModel):
    point_type: str
    name: str
    description: Optional[str] = None
    structure: Optional[List[str]] = None
    key_elements: Optional[List[str]] = None
    example: Optional[str] = None
    applicable_scenarios: Optional[List[str]] = None


class CreateNovelPlanRequest(BaseModel):
    rhythm_mode: str = CoolPointRhythm.UPGRADE_FLOW
    cool_point_density: float = 0.3
    overall_plan: Optional[Dict[str, Any]] = None
    climax_chapters: Optional[List[Dict[str, Any]]] = None


class GenerateNovelPlanRequest(BaseModel):
    total_chapters: int
    rhythm_mode: str = CoolPointRhythm.UPGRADE_FLOW


class CreateChapterPlanRequest(BaseModel):
    chapter_number: int
    curve_pattern: str = "压抬爆收"
    cool_points: Optional[List[Dict[str, Any]]] = None


class GenerateChapterCurveRequest(BaseModel):
    chapter_number: int
    beat_count: int = 5


class CreateScenePointRequest(BaseModel):
    chapter_number: int
    beat_number: int
    point_type: str
    intensity: int
    description: Optional[str] = None
    key_elements: Optional[List[str]] = None
    involved_characters: Optional[List[str]] = None


class ValidateRhythmRequest(BaseModel):
    chapter_number: int
    beats: List[Dict[str, Any]]


class SaveEffectiveTechniqueRequest(BaseModel):
    chapter_number: int
    point_id: str
    effectiveness_score: int
    feedback: str = ""


# =========================================================================
# 爽点类型枚举 API
# =========================================================================

@router.get("/types")
async def get_cool_point_types():
    """获取所有爽点类型"""
    return {"types": [t.value for t in CoolPointType.all()]}


@router.get("/rhythms")
async def get_rhythm_modes():
    """获取所有节奏模式"""
    return {"rhythms": [r.value for r in CoolPointRhythm.all()]}


@router.get("/intensities")
async def get_intensities():
    """获取所有强度等级"""
    return {"intensities": [i.value for i in CoolPointIntensity]}


# =========================================================================
# 爽点模板 API
# =========================================================================

@router.get("/{novel_id}/templates")
async def get_templates(
    novel_id: str,
    point_type: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取爽点模板"""
    service = CoolPointService(db, novel_id)
    templates = await service.get_templates(point_type=point_type, limit=limit)
    return {"templates": templates}


@router.post("/{novel_id}/templates")
async def create_template(
    novel_id: str,
    request: CreateTemplateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建爽点模板"""
    service = CoolPointService(db, novel_id)
    template = await service.create_template(
        user_id=str(current_user.id),
        **request.dict()
    )
    return template


@router.post("/{novel_id}/templates/init")
async def init_default_templates(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """初始化默认模板"""
    service = CoolPointService(db, novel_id)
    await service.init_default_templates(str(current_user.id))
    return {"message": "Default templates initialized"}


# =========================================================================
# 书级爽点规划 API
# =========================================================================

@router.get("/{novel_id}/novel-plan")
async def get_novel_plan(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取书级爽点规划"""
    service = CoolPointService(db, novel_id)
    plan = await service.get_novel_plan()
    return {"plan": plan}


@router.post("/{novel_id}/novel-plan")
async def create_novel_plan(
    novel_id: str,
    request: CreateNovelPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建书级爽点规划"""
    service = CoolPointService(db, novel_id)
    plan = await service.create_novel_plan(**request.dict())
    return plan


@router.post("/{novel_id}/novel-plan/generate")
async def generate_novel_plan(
    novel_id: str,
    request: GenerateNovelPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """AI 生成书级爽点规划"""
    service = CoolPointService(db, novel_id)
    plan = await service.generate_novel_plan(
        total_chapters=request.total_chapters,
        rhythm_mode=request.rhythm_mode
    )
    return plan


# =========================================================================
# 卷级爽点规划 API
# =========================================================================

@router.get("/{novel_id}/volume-plan/{volume_number}")
async def get_volume_plan(
    novel_id: str,
    volume_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取卷级爽点规划"""
    service = CoolPointService(db, novel_id)
    plan = await service.get_volume_plan(volume_number)
    return {"plan": plan}


class CreateVolumePlanRequest(BaseModel):
    volume_number: int
    volume_climax: Optional[Dict[str, Any]] = None
    chapter_distribution: Optional[List[Dict[str, Any]]] = None


@router.post("/{novel_id}/volume-plan")
async def create_volume_plan(
    novel_id: str,
    request: CreateVolumePlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建卷级爽点规划"""
    service = CoolPointService(db, novel_id)
    plan = await service.create_volume_plan(**request.dict())
    return plan


# =========================================================================
# 章级爽点规划 API
# =========================================================================

@router.get("/{novel_id}/chapter-plan/{chapter_number}")
async def get_chapter_plan(
    novel_id: str,
    chapter_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取章级爽点规划"""
    service = CoolPointService(db, novel_id)
    plan = await service.get_chapter_plan(chapter_number)
    return {"plan": plan}


@router.post("/{novel_id}/chapter-plan")
async def create_chapter_plan(
    novel_id: str,
    request: CreateChapterPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建章级爽点规划"""
    service = CoolPointService(db, novel_id)
    plan = await service.create_chapter_plan(**request.dict())
    return plan


@router.post("/{novel_id}/chapter-curve/generate")
async def generate_chapter_curve(
    novel_id: str,
    request: GenerateChapterCurveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """生成章节爽点曲线"""
    service = CoolPointService(db, novel_id)
    curve = await service.generate_chapter_curve(
        chapter_number=request.chapter_number,
        beat_count=request.beat_count
    )
    return curve


# =========================================================================
# 场景爽点 API
# =========================================================================

@router.post("/{novel_id}/scene-point")
async def create_scene_point(
    novel_id: str,
    request: CreateScenePointRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建场景爽点"""
    service = CoolPointService(db, novel_id)
    point = await service.create_scene_cool_point(**request.dict())
    return point


@router.get("/{novel_id}/scene-points/{chapter_number}")
async def get_scene_points(
    novel_id: str,
    chapter_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取章节场景爽点"""
    service = CoolPointService(db, novel_id)
    points = await service.get_scene_cool_points(chapter_number)
    return {"points": points}


# =========================================================================
# 节奏校验 API
# =========================================================================

@router.post("/{novel_id}/validate-rhythm")
async def validate_rhythm(
    novel_id: str,
    request: ValidateRhythmRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """验证章节节奏"""
    service = CoolPointService(db, novel_id)
    result = await service.validate_chapter_rhythm(
        chapter_number=request.chapter_number,
        beats=request.beats
    )
    return result


# =========================================================================
# 爽点统计 API
# =========================================================================

@router.get("/{novel_id}/stats")
async def get_cool_point_stats(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取爽点统计"""
    service = CoolPointService(db, novel_id)
    stats = await service.get_cool_point_stats()
    return stats