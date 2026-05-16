from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime

# =============================================================================
# WorldCategory Schemas
# =============================================================================

class WorldCategoryBase(BaseModel):
    name: str
    icon: Optional[str] = None
    sort_order: Optional[int] = 0

class WorldCategoryCreate(WorldCategoryBase):
    novel_id: str

class WorldCategoryUpdate(BaseModel):
    name: Optional[str] = None
    icon: Optional[str] = None
    sort_order: Optional[int] = None

class WorldCategory(WorldCategoryBase):
    id: str
    novel_id: str
    is_preset: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    entries: List["WorldEntry"] = []
    entry_count: Optional[int] = 0  # 条目数量（用于前端显示）

    class Config:
        from_attributes = True

# =============================================================================
# WorldEntry Schemas
# =============================================================================

class WorldEntryBase(BaseModel):
    name: str
    aliases: Optional[List[str]] = None
    description: Optional[str] = None
    attributes: Optional[Dict[str, Any]] = None
    tags: Optional[List[str]] = None
    related_characters: Optional[List[Dict[str, Any]]] = None
    icon: Optional[str] = None

class WorldEntryCreate(WorldEntryBase):
    category_id: str

class WorldEntryUpdate(BaseModel):
    name: Optional[str] = None
    aliases: Optional[List[str]] = None
    description: Optional[str] = None
    attributes: Optional[Dict[str, Any]] = None
    tags: Optional[List[str]] = None
    related_characters: Optional[List[Dict[str, Any]]] = None
    icon: Optional[str] = None

class WorldEntry(WorldEntryBase):
    id: str
    category_id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# =============================================================================
# WorldRelation Schemas
# =============================================================================

class WorldRelationBase(BaseModel):
    source_id: str
    target_id: str
    relation_type: Optional[str] = None
    description: Optional[str] = None

class WorldRelationCreate(WorldRelationBase):
    novel_id: str

class WorldRelationUpdate(BaseModel):
    relation_type: Optional[str] = None
    description: Optional[str] = None

class WorldRelation(WorldRelationBase):
    id: str
    novel_id: str
    created_at: Optional[datetime] = None

    # 包含关联条目的基本信息
    source_name: Optional[str] = None
    target_name: Optional[str] = None

    class Config:
        from_attributes = True

# =============================================================================
# 预设分类模板
# =============================================================================

PRESET_CATEGORIES = [
    {"name": "时代背景", "icon": "epoch", "sort_order": 1},
    {"name": "力量体系", "icon": "power", "sort_order": 2},
    {"name": "势力组织", "icon": "faction", "sort_order": 3},
    {"name": "种族物种", "icon": "race", "sort_order": 4},
    {"name": "规则法则", "icon": "rule", "sort_order": 5},
    {"name": "历史事件", "icon": "event", "sort_order": 6},
    {"name": "地理位置", "icon": "location", "sort_order": 7},
    {"name": "文化习俗", "icon": "culture", "sort_order": 8},
]

# =============================================================================
# 旧的 WorldMap Schemas (保留用于地图视图)
# =============================================================================

class WorldMapNodeBase(BaseModel):
    name: str
    x: float
    y: float
    width: Optional[float] = 25.0
    height: Optional[float] = 25.0
    description: Optional[str] = None
    type: Optional[str] = None
    parent_id: Optional[str] = None

class WorldMapNodeCreate(WorldMapNodeBase):
    map_id: str

class WorldMapNodeUpdate(BaseModel):
    name: Optional[str] = None
    x: Optional[float] = None
    y: Optional[float] = None
    width: Optional[float] = None
    height: Optional[float] = None
    description: Optional[str] = None
    type: Optional[str] = None
    parent_id: Optional[str] = None

class WorldMapNode(WorldMapNodeBase):
    id: str
    map_id: str

    class Config:
        from_attributes = True

class WorldMapBase(BaseModel):
    name: str
    description: Optional[str] = None

class WorldMapCreate(WorldMapBase):
    novel_id: str

class WorldMapUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None

class WorldMap(WorldMapBase):
    id: str
    novel_id: str
    nodes: List[WorldMapNode] = []

    class Config:
        from_attributes = True

# 更新 forward references
WorldCategory.model_rebuild()