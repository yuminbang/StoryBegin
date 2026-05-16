from sqlalchemy import Column, String, Integer, Text, Float, ForeignKey, Boolean, DateTime, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from ..core.database import Base
import uuid

def generate_uuid():
    return str(uuid.uuid4())

# =============================================================================
# 新的世界观数据模型 (v2)
# =============================================================================

class WorldCategory(Base):
    """世界观分类"""
    __tablename__ = "world_categories"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id", ondelete="CASCADE"), nullable=False)

    name = Column(String(100), nullable=False)  # 分类名称
    icon = Column(String(50))  # 图标标识 (如: epoch, power, faction, race, rule, event, location, culture)
    sort_order = Column(Integer, default=0)  # 排序

    # 是否为预设分类（预设分类不可删除）
    is_preset = Column(Boolean, default=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    novel = relationship("Novel", back_populates="world_categories")
    entries = relationship("WorldEntry", back_populates="category", cascade="all, delete-orphan")


class WorldEntry(Base):
    """世界观条目"""
    __tablename__ = "world_entries"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    category_id = Column(String(36), ForeignKey("world_categories.id", ondelete="CASCADE"), nullable=False)

    name = Column(String(255), nullable=False)  # 条目名称
    aliases = Column(JSON, default=list)  # 别名列表 ["别名1", "别名2"]
    description = Column(Text)  # 详细描述
    attributes = Column(JSON, default=dict)  # 自定义属性键值对 {"建立时间": "1000年", "人口": "5000"}
    tags = Column(JSON, default=list)  # 标签 ["魔法", "神秘"]

    # 关联角色（可选）[{"id": "xxx", "name": "角色名", "relation": "关系描述"}]
    related_characters = Column(JSON, default=list)

    # 图标/图片路径
    icon = Column(String(255))

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    category = relationship("WorldCategory", back_populates="entries")
    # 关联关系（作为源和目标）
    source_relations = relationship("WorldRelation", foreign_keys="WorldRelation.source_id", back_populates="source", cascade="all, delete-orphan")
    target_relations = relationship("WorldRelation", foreign_keys="WorldRelation.target_id", back_populates="target", cascade="all, delete-orphan")


class WorldRelation(Base):
    """世界观条目关联关系"""
    __tablename__ = "world_relations"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id", ondelete="CASCADE"), nullable=False)

    source_id = Column(String(36), ForeignKey("world_entries.id", ondelete="CASCADE"), nullable=False)
    target_id = Column(String(36), ForeignKey("world_entries.id", ondelete="CASCADE"), nullable=False)

    relation_type = Column(String(100))  # 关系类型：敌对、同盟、从属、贸易、联盟等
    description = Column(Text)  # 关系详细描述

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    source = relationship("WorldEntry", foreign_keys=[source_id], back_populates="source_relations")
    target = relationship("WorldEntry", foreign_keys=[target_id], back_populates="target_relations")


# =============================================================================
# 旧的地图模型 (保留用于地图视图)
# =============================================================================

class WorldMap(Base):
    __tablename__ = "world_maps"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    novel_id = Column(String(36), ForeignKey("novels.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    # Relationships
    novel = relationship("Novel", back_populates="world_maps")
    nodes = relationship("WorldMapNode", back_populates="map", cascade="all, delete-orphan")


class WorldMapNode(Base):
    __tablename__ = "world_map_nodes"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    map_id = Column(String(36), ForeignKey("world_maps.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    x = Column(Float, nullable=False)
    y = Column(Float, nullable=False)
    width = Column(Float, default=25.0)
    height = Column(Float, default=25.0)
    description = Column(Text, nullable=True)
    type = Column(String(50), nullable=True) # e.g., location, character, event
    parent_id = Column(String(36), ForeignKey("world_map_nodes.id", ondelete="SET NULL"), nullable=True)

    # Relationships
    map = relationship("WorldMap", back_populates="nodes")
    children = relationship("WorldMapNode", backref="parent", remote_side=[id])