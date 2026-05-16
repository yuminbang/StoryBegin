from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List, Tuple, Optional, Dict, Any
import re
from app.models.world import WorldMap, WorldMapNode, WorldCategory, WorldEntry, WorldRelation
from app.schemas.world import (
    WorldMapCreate, WorldMapUpdate, WorldMapNodeCreate, WorldMapNodeUpdate,
    WorldCategoryCreate, WorldCategoryUpdate,
    WorldEntryCreate, WorldEntryUpdate,
    WorldRelationCreate, WorldRelationUpdate,
    PRESET_CATEGORIES
)

WORLD_CATEGORY_ALIAS_MAP: Dict[str, List[str]] = {
    "时代背景": ["时代背景", "历史背景", "社会背景", "时代设定", "背景设定", "世界背景"],
    "力量体系": ["力量体系", "能力体系", "修炼体系", "魔法体系", "超能体系", "规则体系", "法则体系"],
    "势力组织": ["势力组织", "阵营组织", "组织势力", "门派组织", "政权组织"],
    "种族物种": ["种族物种", "种族", "物种", "生物种族"],
    "规则法则": ["规则法则", "规则", "法则", "底层规则"],
    "历史事件": ["历史事件", "关键事件", "历史节点", "重大事件"],
    "地理位置": ["地理位置", "地图", "区域版图", "地点设定", "地理设定"],
    "文化习俗": ["文化习俗", "文化", "风俗", "礼俗信仰"],
}

WORLD_CATEGORY_ICON_MAP: Dict[str, str] = {item["name"]: item["icon"] for item in PRESET_CATEGORIES}


def normalize_category_key(text: str) -> str:
    return re.sub(r"[\s\-_，,。.!！?？:：;；/\\()（）【】\[\]]+", "", (text or "").strip().lower())


def canonicalize_category_name(name: str) -> str:
    raw = (name or "").strip()
    if not raw:
        return ""
    normalized = normalize_category_key(raw)
    for canonical, aliases in WORLD_CATEGORY_ALIAS_MAP.items():
        for alias in aliases:
            alias_key = normalize_category_key(alias)
            if normalized == alias_key:
                return canonical
    return raw


def _find_matching_category(categories: List[WorldCategory], category_name: str) -> Optional[WorldCategory]:
    canonical_name = canonicalize_category_name(category_name)
    if not canonical_name:
        return None
    target_key = normalize_category_key(canonical_name)
    for item in categories:
        existing_key = normalize_category_key(canonicalize_category_name(item.name or ""))
        if existing_key == target_key:
            return item
    return None


def get_category_by_name(db: Session, novel_id: str, category_name: str) -> Optional[WorldCategory]:
    categories = get_categories_by_novel(db, novel_id)
    return _find_matching_category(categories, category_name)


def get_categories_by_name(db: Session, novel_id: str, category_name: str) -> List[WorldCategory]:
    categories = get_categories_by_novel(db, novel_id)
    canonical_name = canonicalize_category_name(category_name)
    if not canonical_name:
        return []
    target_key = normalize_category_key(canonical_name)
    return [
        category
        for category in categories
        if normalize_category_key(canonicalize_category_name(category.name or "")) == target_key
    ]


def choose_primary_category(categories: List[WorldCategory]) -> Optional[WorldCategory]:
    if not categories:
        return None
    sorted_group = sorted(
        categories,
        key=lambda item: (
            0 if item.is_preset else 1,
            item.sort_order if item.sort_order is not None else 99999,
            str(item.created_at or ""),
            item.id,
        ),
    )
    return sorted_group[0]


def _merge_text(base_text: Optional[str], incoming_text: Optional[str]) -> Optional[str]:
    base = (base_text or "").strip()
    incoming = (incoming_text or "").strip()
    if not base:
        return incoming or None
    if not incoming or incoming == base:
        return base
    return f"{base}\n\n补充：{incoming}"


def _merge_string_list(base_items: Optional[List[Any]], incoming_items: Optional[List[Any]]) -> List[str]:
    values: List[str] = []
    seen = set()
    for collection in [base_items or [], incoming_items or []]:
        for item in collection:
            text = str(item or "").strip()
            if not text:
                continue
            key = text.lower()
            if key in seen:
                continue
            seen.add(key)
            values.append(text)
    return values


def merge_category_entries(db: Session, source_category_id: str, target_category_id: str) -> Dict[str, int]:
    if not source_category_id or not target_category_id or source_category_id == target_category_id:
        return {"moved": 0, "merged": 0}

    source_entries = db.query(WorldEntry).filter(WorldEntry.category_id == source_category_id).all()
    target_entries = db.query(WorldEntry).filter(WorldEntry.category_id == target_category_id).all()
    target_map = {(item.name or "").strip().lower(): item for item in target_entries}

    moved = 0
    merged = 0
    for source_entry in source_entries:
        key = (source_entry.name or "").strip().lower()
        target_entry = target_map.get(key)
        if not target_entry:
            source_entry.category_id = target_category_id
            moved += 1
            target_map[key] = source_entry
            continue

        target_entry.description = _merge_text(target_entry.description, source_entry.description)
        target_entry.tags = _merge_string_list(target_entry.tags, source_entry.tags)
        target_entry.aliases = _merge_string_list(target_entry.aliases, source_entry.aliases)

        if not target_entry.attributes and source_entry.attributes:
            target_entry.attributes = source_entry.attributes
        if not target_entry.related_characters and source_entry.related_characters:
            target_entry.related_characters = source_entry.related_characters
        if not target_entry.icon and source_entry.icon:
            target_entry.icon = source_entry.icon

        db.delete(source_entry)
        merged += 1

    db.commit()
    return {"moved": moved, "merged": merged}

# =============================================================================
# WorldCategory 服务
# =============================================================================

def get_categories_by_novel(db: Session, novel_id: str) -> List[WorldCategory]:
    """获取小说的所有世界观分类"""
    return db.query(WorldCategory).filter(
        WorldCategory.novel_id == novel_id
    ).order_by(WorldCategory.sort_order).all()

def get_category(db: Session, category_id: str) -> Optional[WorldCategory]:
    """获取单个分类"""
    return db.query(WorldCategory).filter(WorldCategory.id == category_id).first()

def create_category(db: Session, category_in: WorldCategoryCreate) -> WorldCategory:
    """创建分类"""
    payload = category_in.model_dump()
    payload["name"] = canonicalize_category_name(payload.get("name", ""))
    if not payload["name"]:
        raise ValueError("分类名称不能为空")

    existing = get_category_by_name(db, payload["novel_id"], payload["name"])
    if existing:
        return existing

    if not payload.get("icon"):
        payload["icon"] = WORLD_CATEGORY_ICON_MAP.get(payload["name"], "custom")

    db_category = WorldCategory(**payload)
    db.add(db_category)
    db.commit()
    db.refresh(db_category)
    return db_category

def update_category(db: Session, category_id: str, category_in: WorldCategoryUpdate) -> Optional[WorldCategory]:
    """更新分类"""
    db_category = get_category(db, category_id)
    if db_category:
        update_data = category_in.model_dump(exclude_unset=True)
        if "name" in update_data:
            canonical_name = canonicalize_category_name(update_data["name"] or "")
            if not canonical_name:
                raise ValueError("分类名称不能为空")
            existing = get_category_by_name(db, db_category.novel_id, canonical_name)
            if existing and existing.id != db_category.id:
                raise ValueError(f"分类 '{canonical_name}' 已存在")
            update_data["name"] = canonical_name
            if not update_data.get("icon"):
                update_data["icon"] = db_category.icon or WORLD_CATEGORY_ICON_MAP.get(canonical_name, "custom")
        for key, value in update_data.items():
            setattr(db_category, key, value)
        db.commit()
        db.refresh(db_category)
    return db_category

def delete_category(db: Session, category_id: str) -> Optional[WorldCategory]:
    """删除分类"""
    db_category = get_category(db, category_id)
    if db_category:
        db.delete(db_category)
        db.commit()
        return db_category
    return None


def delete_category_by_name(db: Session, novel_id: str, category_name: str) -> Optional[WorldCategory]:
    category = get_category_by_name(db, novel_id, category_name)
    if not category:
        return None
    return delete_category(db, category.id)


def deduplicate_categories(db: Session, novel_id: str) -> List[Dict[str, Any]]:
    """
    清理同义归一后的重复分类：
    - 保留优先级最高的一项（优先预设，其次 sort_order 最小）
    - 删除其余重复分类
    """
    categories = get_categories_by_novel(db, novel_id)
    grouped: Dict[str, List[WorldCategory]] = {}
    for category in categories:
        key = normalize_category_key(canonicalize_category_name(category.name or ""))
        if not key:
            continue
        grouped.setdefault(key, []).append(category)

    actions: List[Dict[str, Any]] = []
    for same_categories in grouped.values():
        if len(same_categories) <= 1:
            continue

        keep = choose_primary_category(same_categories)
        if not keep:
            continue
        for candidate in same_categories:
            if candidate.id == keep.id:
                continue
            merge_stats = merge_category_entries(db, candidate.id, keep.id)
            deleted = delete_category(db, candidate.id)
            if deleted:
                actions.append(
                    {
                        "action": "dedupe_delete_category",
                        "category": deleted.name,
                        "deleted_id": deleted.id,
                        "keep_category": keep.name,
                        "keep_id": keep.id,
                        "moved_entries": merge_stats.get("moved", 0),
                        "merged_entries": merge_stats.get("merged", 0),
                    }
                )

    return actions

def init_preset_categories(db: Session, novel_id: str) -> List[WorldCategory]:
    """初始化预设分类"""
    # 检查是否已有分类
    existing = db.query(WorldCategory).filter(WorldCategory.novel_id == novel_id).first()
    if existing:
        return get_categories_by_novel(db, novel_id)

    # 创建预设分类
    categories = []
    for preset in PRESET_CATEGORIES:
        db_category = WorldCategory(
            novel_id=novel_id,
            name=preset["name"],
            icon=preset["icon"],
            sort_order=preset["sort_order"],
            is_preset=True
        )
        db.add(db_category)
        categories.append(db_category)

    db.commit()
    for cat in categories:
        db.refresh(cat)
    return categories

# =============================================================================
# WorldEntry 服务
# =============================================================================

def get_entries_by_category(db: Session, category_id: str) -> List[WorldEntry]:
    """获取分类下的所有条目"""
    return db.query(WorldEntry).filter(WorldEntry.category_id == category_id).all()

def get_entries_by_novel(db: Session, novel_id: str) -> List[WorldEntry]:
    """获取小说的所有世界观条目"""
    return db.query(WorldEntry).join(WorldCategory).filter(
        WorldCategory.novel_id == novel_id
    ).all()

def get_entry(db: Session, entry_id: str) -> Optional[WorldEntry]:
    """获取单个条目"""
    return db.query(WorldEntry).filter(WorldEntry.id == entry_id).first()

def create_entry(db: Session, entry_in: WorldEntryCreate) -> WorldEntry:
    """创建条目"""
    db_entry = WorldEntry(**entry_in.model_dump())
    db.add(db_entry)
    db.commit()
    db.refresh(db_entry)
    return db_entry

def update_entry(db: Session, entry_id: str, entry_in: WorldEntryUpdate) -> Optional[WorldEntry]:
    """更新条目"""
    db_entry = get_entry(db, entry_id)
    if db_entry:
        update_data = entry_in.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_entry, key, value)
        db.commit()
        db.refresh(db_entry)
    return db_entry

def delete_entry(db: Session, entry_id: str) -> Optional[WorldEntry]:
    """删除条目"""
    db_entry = get_entry(db, entry_id)
    if db_entry:
        db.delete(db_entry)
        db.commit()
        return db_entry
    return None

def search_entries(db: Session, novel_id: str, query: str) -> List[WorldEntry]:
    """搜索条目"""
    return db.query(WorldEntry).join(WorldCategory).filter(
        WorldCategory.novel_id == novel_id,
        or_(
            WorldEntry.name.ilike(f"%{query}%"),
            WorldEntry.description.ilike(f"%{query}%"),
            WorldEntry.aliases.ilike(f'%"{query}%"')  # JSON array search
        )
    ).all()

def get_entry_count_by_category(db: Session, category_id: str) -> int:
    """获取分类下的条目数量"""
    return db.query(WorldEntry).filter(WorldEntry.category_id == category_id).count()

# =============================================================================
# WorldRelation 服务
# =============================================================================

def get_relations_by_novel(db: Session, novel_id: str) -> List[dict]:
    """获取小说的所有关联关系（包含条目名称）"""
    relations = db.query(WorldRelation).filter(
        WorldRelation.novel_id == novel_id
    ).all()

    # 获取条目名称映射
    entry_ids = set()
    for r in relations:
        entry_ids.add(r.source_id)
        entry_ids.add(r.target_id)

    entries = db.query(WorldEntry).filter(WorldEntry.id.in_(entry_ids)).all()
    entry_map = {e.id: e.name for e in entries}

    # 构建返回数据
    result = []
    for r in relations:
        result.append({
            "id": r.id,
            "novel_id": r.novel_id,
            "source_id": r.source_id,
            "target_id": r.target_id,
            "source_name": entry_map.get(r.source_id, ""),
            "target_name": entry_map.get(r.target_id, ""),
            "relation_type": r.relation_type,
            "description": r.description,
            "created_at": r.created_at
        })
    return result

def create_relation(db: Session, relation_in: WorldRelationCreate) -> WorldRelation:
    """创建关联关系"""
    db_relation = WorldRelation(**relation_in.model_dump())
    db.add(db_relation)
    db.commit()
    db.refresh(db_relation)
    return db_relation

def delete_relation(db: Session, relation_id: str) -> Optional[WorldRelation]:
    """删除关联关系"""
    db_relation = db.query(WorldRelation).filter(WorldRelation.id == relation_id).first()
    if db_relation:
        db.delete(db_relation)
        db.commit()
        return db_relation
    return None

# =============================================================================
# 旧的 WorldMap 服务 (保留用于地图视图)
# =============================================================================

def get_world_maps_by_novel(db: Session, novel_id: str):
    return db.query(WorldMap).filter(WorldMap.novel_id == novel_id).all()

def get_world_map(db: Session, map_id: str):
    return db.query(WorldMap).filter(WorldMap.id == map_id).first()

def create_world_map(db: Session, map_in: WorldMapCreate):
    db_map = WorldMap(**map_in.model_dump())
    db.add(db_map)
    db.commit()
    db.refresh(db_map)
    return db_map

def update_world_map(db: Session, map_id: str, map_in: WorldMapUpdate):
    db_map = get_world_map(db, map_id)
    if db_map:
        update_data = map_in.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_map, key, value)
        db.commit()
        db.refresh(db_map)
    return db_map

def delete_world_map(db: Session, map_id: str):
    db_map = get_world_map(db, map_id)
    if db_map:
        db.delete(db_map)
        db.commit()
    return db_map

# Node operations
def get_nodes_by_map(db: Session, map_id: str):
    return db.query(WorldMapNode).filter(WorldMapNode.map_id == map_id).all()

def create_node(db: Session, node_in: WorldMapNodeCreate):
    db_node = WorldMapNode(**node_in.model_dump())
    db.add(db_node)
    db.commit()
    db.refresh(db_node)
    return db_node

def update_node(db: Session, node_id: str, node_in: WorldMapNodeUpdate):
    db_node = db.query(WorldMapNode).filter(WorldMapNode.id == node_id).first()
    if db_node:
        update_data = node_in.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_node, key, value)
        db.commit()
        db.refresh(db_node)
    return db_node

def delete_node(db: Session, node_id: str):
    db_node = db.query(WorldMapNode).filter(WorldMapNode.id == node_id).first()
    if db_node:
        db.delete(db_node)
        db.commit()
    return db_node
