from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from typing import List
from ..core.database import get_db
from ..core.security import get_current_active_user
from ..models.user import User
from ..schemas.world import (
    WorldCategory, WorldCategoryCreate, WorldCategoryUpdate,
    WorldEntry, WorldEntryCreate, WorldEntryUpdate,
    WorldRelation, WorldRelationCreate,
    WorldMap, WorldMapCreate, WorldMapUpdate,
    WorldMapNode, WorldMapNodeCreate, WorldMapNodeUpdate
)
from ..services import world_service

router = APIRouter()

# =============================================================================
# WorldCategory 端点
# =============================================================================

@router.get("/novel/{novel_id}/categories", response_model=List[WorldCategory])
def get_categories(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """获取小说的所有世界观分类"""
    # 读取时自动做一次去重清理，确保分类唯一（历史脏数据修复）
    world_service.deduplicate_categories(db, novel_id)
    categories = world_service.get_categories_by_novel(db, novel_id)
    # 添加条目数量
    for cat in categories:
        cat.entry_count = world_service.get_entry_count_by_category(db, cat.id)
    return categories

@router.post("/categories", response_model=WorldCategory)
def create_category(
    category_in: WorldCategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """创建分类"""
    existed = world_service.get_category_by_name(db, category_in.novel_id, category_in.name)
    if existed:
        raise HTTPException(status_code=400, detail=f"分类 '{existed.name}' 已存在")
    try:
        return world_service.create_category(db, category_in)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

@router.put("/categories/{category_id}", response_model=WorldCategory)
def update_category(
    category_id: str,
    category_in: WorldCategoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """更新分类"""
    db_category = world_service.get_category(db, category_id)
    if not db_category:
        raise HTTPException(status_code=404, detail="Category not found")

    if category_in.name:
        existed = world_service.get_category_by_name(db, db_category.novel_id, category_in.name)
        if existed and existed.id != category_id:
            raise HTTPException(status_code=400, detail=f"分类 '{existed.name}' 已存在")

    try:
        category = world_service.update_category(db, category_id, category_in)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    return category

@router.delete("/categories/{category_id}")
def delete_category(
    category_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """删除分类"""
    category = world_service.delete_category(db, category_id)
    if not category:
        raise HTTPException(status_code=400, detail="Category not found")
    return {"ok": True}

@router.post("/novel/{novel_id}/init", response_model=List[WorldCategory])
def init_preset_categories(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """初始化预设分类"""
    categories = world_service.init_preset_categories(db, novel_id)
    for cat in categories:
        cat.entry_count = 0
    return categories

# =============================================================================
# WorldEntry 端点
# =============================================================================

@router.get("/categories/{category_id}/entries", response_model=List[WorldEntry])
def get_entries_by_category(
    category_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """获取分类下的所有条目"""
    return world_service.get_entries_by_category(db, category_id)

@router.get("/novel/{novel_id}/entries", response_model=List[WorldEntry])
def get_entries_by_novel(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """获取小说的所有条目"""
    return world_service.get_entries_by_novel(db, novel_id)

@router.get("/entries/{entry_id}", response_model=WorldEntry)
def get_entry(
    entry_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """获取单个条目"""
    entry = world_service.get_entry(db, entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    return entry

@router.post("/entries", response_model=WorldEntry)
def create_entry(
    entry_in: WorldEntryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """创建条目"""
    return world_service.create_entry(db, entry_in)

@router.put("/entries/{entry_id}", response_model=WorldEntry)
def update_entry(
    entry_id: str,
    entry_in: WorldEntryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """更新条目"""
    entry = world_service.update_entry(db, entry_id, entry_in)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    return entry

@router.delete("/entries/{entry_id}")
def delete_entry(
    entry_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """删除条目"""
    entry = world_service.delete_entry(db, entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    return {"ok": True}

@router.get("/novel/{novel_id}/search")
def search_entries(
    novel_id: str,
    q: str = "",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """搜索条目"""
    if not q:
        return []
    entries = world_service.search_entries(db, novel_id, q)
    # 添加分类信息
    result = []
    for entry in entries:
        category = world_service.get_category(db, entry.category_id)
        result.append({
            **{"category_name": category.name if category else "", "category_icon": category.icon if category else ""},
            **entry.__dict__
        })
    return result

# =============================================================================
# WorldRelation 端点
# =============================================================================

@router.get("/novel/{novel_id}/relations", response_model=List[dict])
def get_relations(
    novel_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """获取小说的所有关联关系"""
    return world_service.get_relations_by_novel(db, novel_id)

@router.post("/relations", response_model=WorldRelation)
def create_relation(
    relation_in: WorldRelationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """创建关联关系"""
    return world_service.create_relation(db, relation_in)

@router.delete("/relations/{relation_id}")
def delete_relation(
    relation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """删除关联关系"""
    relation = world_service.delete_relation(db, relation_id)
    if not relation:
        raise HTTPException(status_code=404, detail="Relation not found")
    return {"ok": True}

# =============================================================================
# 旧的 WorldMap 端点 (保留用于地图视图)
# =============================================================================

@router.get("/novel/{novel_id}/maps", response_model=List[WorldMap])
def get_world_maps(
    novel_id: str,
    db: Session = Depends(get_db)
):
    """获取小说的所有地图"""
    return world_service.get_world_maps_by_novel(db, novel_id)

@router.get("/maps/{map_id}", response_model=WorldMap)
def get_world_map(
    map_id: str,
    db: Session = Depends(get_db)
):
    """获取单个地图"""
    world_map = world_service.get_world_map(db, map_id)
    if not world_map:
        raise HTTPException(status_code=404, detail="World map not found")
    return world_map

@router.post("/maps", response_model=WorldMap)
def create_world_map(
    map_in: WorldMapCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """创建地图"""
    return world_service.create_world_map(db, map_in)

@router.put("/maps/{map_id}", response_model=WorldMap)
def update_world_map(
    map_id: str,
    map_in: WorldMapUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """更新地图"""
    world_map = world_service.update_world_map(db, map_id, map_in)
    if not world_map:
        raise HTTPException(status_code=404, detail="World map not found")
    return world_map

@router.delete("/maps/{map_id}")
def delete_world_map(
    map_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """删除地图"""
    world_map = world_service.delete_world_map(db, map_id)
    if not world_map:
        raise HTTPException(status_code=404, detail="World map not found")
    return {"ok": True}

# Node operations
@router.post("/nodes", response_model=WorldMapNode)
def create_node(
    node_in: WorldMapNodeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """创建地图节点"""
    return world_service.create_node(db, node_in)

@router.put("/nodes/{node_id}", response_model=WorldMapNode)
def update_node(
    node_id: str,
    node_in: WorldMapNodeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """更新地图节点"""
    node = world_service.update_node(db, node_id, node_in)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    return node

@router.delete("/nodes/{node_id}")
def delete_node(
    node_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """删除地图节点"""
    node = world_service.delete_node(db, node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    return {"ok": True}
