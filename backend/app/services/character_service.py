from sqlalchemy.orm import Session
from ..models.character import Character
from ..models.relationship import Relationship
from ..schemas.character import CharacterCreate, CharacterUpdate
from ..schemas.prompt import PromptTemplateCreate
from .llm_service import llm_service
from .prompt_service import prompt_service
from . import world_service
from typing import List, Optional, Dict

DEFAULT_NAME_GENERATION_PROMPT = """你是一个小说创作助手。请根据用户的输入（角色简介），为角色生成一个合适的中文名字。
要求：
1. 只返回名字，不要包含其他内容。
2. 名字要符合角色简介的设定。
3. 如果简介中有暗示名字，优先使用暗示的名字。"""

async def generate_name(db: Session, description: str, user_id: str = None) -> str:
    prompt_name = "generate_character_name"
    prompt_template = prompt_service.get_prompt_by_name(db, prompt_name)
    
    if not prompt_template:
        # Create default prompt if not exists
        new_prompt = PromptTemplateCreate(
            name=prompt_name,
            zh_content=DEFAULT_NAME_GENERATION_PROMPT,
            active_language="zh",
            description="Generate character name based on description",
            tags=["character", "generation"]
        )
        # Use 'system' as user_id for auto-generated prompts
        prompt_template = prompt_service.create_prompt(db, "system", new_prompt)
    
    system_prompt_content = prompt_template.zh_content or DEFAULT_NAME_GENERATION_PROMPT
    
    return await llm_service.generate_response(description, system_prompt=system_prompt_content, db=db, user_id=user_id)

def get_character(db: Session, character_id: str):
    character = db.query(Character).filter(Character.id == character_id).first()
    if character and character.faction:
        alias_map = _build_faction_alias_map(db, character.novel_id)
        if alias_map and _normalize_text(character.faction) not in alias_map:
            character.faction = None
            db.commit()
            db.refresh(character)
    return character


def _normalize_text(value: Optional[str]) -> str:
    return str(value or "").strip().lower()


def _build_faction_alias_map(db: Session, novel_id: str) -> Dict[str, str]:
    """
    构建 阵营别名->标准阵营名 的映射。
    数据来源：世界观分类“势力组织”的所有条目（name + aliases）。
    """
    alias_map: Dict[str, str] = {}
    categories = world_service.get_categories_by_name(db, novel_id, "势力组织")
    if not categories:
        return alias_map

    category_ids = {item.id for item in categories}
    entries = world_service.get_entries_by_novel(db, novel_id)
    for entry in entries:
        if entry.category_id not in category_ids:
            continue
        canonical_name = str(entry.name or "").strip()
        if not canonical_name:
            continue
        key = _normalize_text(canonical_name)
        if key:
            alias_map[key] = canonical_name

        aliases = entry.aliases if isinstance(entry.aliases, list) else []
        for alias in aliases:
            alias_key = _normalize_text(str(alias))
            if alias_key:
                alias_map[alias_key] = canonical_name
    return alias_map


def normalize_faction_for_novel(db: Session, novel_id: str, faction: Optional[str]) -> Optional[str]:
    """
    严格校验角色阵营，必须来自世界观“势力组织”条目（含别名）。
    """
    raw = str(faction or "").strip()
    if not raw:
        return None

    alias_map = _build_faction_alias_map(db, novel_id)
    if not alias_map:
        raise ValueError("当前世界观未配置“势力组织”，不能设置角色阵营。请先在世界观中创建势力组织条目。")

    matched = alias_map.get(_normalize_text(raw))
    if matched:
        return matched

    options = sorted(set(alias_map.values()))
    preview = "、".join(options[:10]) if options else "（无）"
    raise ValueError(f"角色阵营“{raw}”不在世界观势力组织中。可选阵营：{preview}")


def sanitize_invalid_factions(db: Session, novel_id: str) -> int:
    """
    清洗历史脏数据：若角色 faction 不在势力组织白名单中，则置空。
    仅在势力组织已配置时执行。
    """
    alias_map = _build_faction_alias_map(db, novel_id)
    if not alias_map:
        return 0

    changed = 0
    chars = db.query(Character).filter(Character.novel_id == novel_id).all()
    for char in chars:
        current = str(char.faction or "").strip()
        if not current:
            continue
        if _normalize_text(current) not in alias_map:
            char.faction = None
            changed += 1

    if changed > 0:
        db.commit()
    return changed


def get_allowed_factions(db: Session, novel_id: str) -> List[str]:
    alias_map = _build_faction_alias_map(db, novel_id)
    return sorted(set(alias_map.values()))

def get_characters_by_novel(db: Session, novel_id: str, skip: int = 0, limit: int = 100):
    sanitize_invalid_factions(db, novel_id)
    query = db.query(Character).filter(Character.novel_id == novel_id)
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    return items, total

def create_character(db: Session, character: CharacterCreate):
    payload = character.model_dump()
    payload["faction"] = normalize_faction_for_novel(db, payload["novel_id"], payload.get("faction"))
    db_character = Character(**payload)
    db.add(db_character)
    db.commit()
    db.refresh(db_character)
    return db_character

def update_character(db: Session, character_id: str, character: CharacterUpdate):
    db_character = get_character(db, character_id)
    if not db_character:
        return None
    
    update_data = character.model_dump(exclude_unset=True)
    target_novel_id = update_data.get("novel_id") or db_character.novel_id
    if "faction" in update_data:
        update_data["faction"] = normalize_faction_for_novel(db, target_novel_id, update_data.get("faction"))
    elif "novel_id" in update_data and db_character.faction:
        # 若切换小说且未显式修改 faction，也要校验原 faction 在新小说下是否合法
        _ = normalize_faction_for_novel(db, target_novel_id, db_character.faction)

    for key, value in update_data.items():
        setattr(db_character, key, value)
    
    db.commit()
    db.refresh(db_character)
    return db_character

def delete_character(db: Session, character_id: str):
    db_character = get_character(db, character_id)
    if db_character:
        # Delete related relationships first
        db.query(Relationship).filter(
            (Relationship.source_character_id == character_id) | 
            (Relationship.target_character_id == character_id)
        ).delete(synchronize_session=False)
        
        db.delete(db_character)
        db.commit()
    return db_character
