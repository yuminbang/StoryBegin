
import json
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from app.services.character_service import create_character, get_characters_by_novel, update_character, delete_character, get_character
from app.services import character_service as character_service_module
from app.services.world_service import (
    # 新的世界观服务
    get_categories_by_novel, get_entries_by_novel, get_entry, create_entry, update_entry, delete_entry,
    search_entries, create_category, delete_category, init_preset_categories,
    get_category_by_name, get_categories_by_name, canonicalize_category_name,
    # 旧的地图服务（保留）
    create_node, get_world_maps_by_novel, create_world_map, update_node, delete_node, update_world_map, delete_world_map
)
from app.services.novel_service import novel_service
from app.services.chapter_service import chapter_service
from app.services.volume_service import volume_service
from app.services.author_style_service import author_style_service
from app.services.material_service import material_service
from app.services.image_service import image_service
from app.services.llm_service import llm_service
from app.services.prompt_service import prompt_service
from app.schemas.character import CharacterCreate, CharacterUpdate
from app.schemas.world import (
    WorldMapCreate, WorldMapNodeCreate, WorldMapNodeUpdate, WorldMapUpdate,
    WorldCategoryCreate, WorldEntryCreate, WorldEntryUpdate
)
from app.schemas.chapter import ChapterCreate, ChapterUpdate
from app.schemas.volume import VolumeCreate, VolumeUpdate
from app.schemas.novel import NovelUpdate, NovelCreate
from app.models.novel import Novel as NovelModel
from app.models.character import Character as CharacterModel
from app.models.relationship import Relationship as RelationshipModel
from app.schemas.author_style import AuthorStyleCreate
from app.schemas.material import MaterialCreate, MaterialUpdate
from app.models.user import User

from app.core.database import SessionLocal

from langchain_core.tools import tool

# -----------------------------------------------------------------------------
# Helper Functions
# -----------------------------------------------------------------------------

def get_db_novel(db: Session, novel_id: str):
    """
    Helper to fetch a novel by ID without user context restriction.
    This is used by tools to ensure the novel exists and to get its owner (user_id).
    """
    return novel_service.get_novel_by_id_only(db, novel_id)

# -----------------------------------------------------------------------------
# Tool Implementations
# -----------------------------------------------------------------------------

# --- Novel Tools ---

from app.core.context import current_user_id_ctx

@tool
async def create_novel_tool(title: str, synopsis: str = None, expected_word_count: int = 0, genres: str = None) -> str:
    """
    创建一个新的小说。
    genres: 逗号分隔的类型字符串，例如 "科幻,悬疑"。
    """
    import logging
    import asyncio
    logger = logging.getLogger("uvicorn")
    
    # 优先从上下文获取当前用户
    # Since this is an async tool, it runs in the context of the workflow task, so the context var is available.
    user_id = current_user_id_ctx.get()
    logger.info(f"Create Novel Tool - Context User ID: {user_id}")
    
    def _sync_create_novel(uid):
        with SessionLocal() as db:
            try:
                user = None
                if uid:
                    user = db.query(User).filter(User.id == uid).first()
                
                if not user:
                     # Fallback for demo or if context not set (legacy behavior)
                     # logger.warning("No user in context, falling back to first user")
                     user = db.query(User).first()
                
                if not user:
                    return "系统中没有用户，无法创建小说。"
                
                genre_list = [g.strip() for g in genres.split(",")] if genres else []
                
                # 直接使用 Model 创建，避免 Service 层的异步和参数不匹配问题
                db_novel = NovelModel(
                    title=title,
                    synopsis=synopsis,
                    expected_word_count=expected_word_count,
                    genres=genre_list,
                    status="连载中",
                    user_id=user.id, 
                    current_words=0,
                    current_chapters=0
                )
                db.add(db_novel)
                db.commit()
                db.refresh(db_novel)
                
                return f"成功创建小说: {db_novel.title} (ID: {db_novel.id})"
            except Exception as e:
                return f"创建小说失败: {str(e)}"

    return await asyncio.to_thread(_sync_create_novel, user_id)

@tool
async def list_novels_tool() -> str:
    """
    列出当前用户的所有小说。
    返回小说ID、标题、状态、字数等信息。
    """
    import asyncio
    from app.core.context import current_user_id_ctx
    
    user_id = current_user_id_ctx.get()
    
    def _sync_list_novels(uid):
        with SessionLocal() as db:
            try:
                # If no context user, fallback (though usually context is set)
                if not uid:
                     # For safety, maybe return empty or try to find a user if allowed?
                     # Let's try to find the first user for demo purposes if not set, same as create_novel
                     user = db.query(User).first()
                     if user:
                         uid = user.id
                     else:
                         return "未找到用户，无法列出小说。"

                novels = novel_service.get_novels(db, uid)
                if not novels:
                    return "当前没有小说。"
                
                result = []
                for n in novels:
                    result.append(f"ID: {n.id}, 标题: {n.title}, 状态: {n.status}, 字数: {n.current_words}/{n.expected_word_count}")
                return "\n".join(result)
            except Exception as e:
                return f"获取小说列表失败: {str(e)}"

    return await asyncio.to_thread(_sync_list_novels, user_id)

@tool
async def delete_novel_tool(novel_id: str) -> str:
    """
    删除指定小说。
    注意：此操作不可恢复，将删除小说及其所有卷、章节、角色、设定等数据。
    """
    import asyncio
    from app.core.context import current_user_id_ctx
    
    user_id = current_user_id_ctx.get()
    
    def _sync_delete_novel(uid):
        with SessionLocal() as db:
            try:
                # Fallback user logic
                if not uid:
                     user = db.query(User).first()
                     if user:
                         uid = user.id
                     else:
                         return "未找到用户，无法删除小说。"

                success = novel_service.delete_novel(db, novel_id, uid)
                if success:
                    return f"成功删除小说 (ID: {novel_id})"
                else:
                    return "小说不存在或删除失败。"
            except Exception as e:
                return f"删除小说失败: {str(e)}"

    return await asyncio.to_thread(_sync_delete_novel, user_id)

@tool
async def get_novel_info_tool(novel_id: str) -> str:
    """
    获取小说详细信息，包括标题、简介、大纲、当前进度等。
    """
    import asyncio
    def _sync_get_info():
        with SessionLocal() as db:
            try:
                novel = get_db_novel(db, novel_id)
                if not novel:
                    return "小说不存在"
                
                outline_content = "暂无"
                if novel.outline:
                    if isinstance(novel.outline, dict):
                        outline_content = novel.outline.get("text", "")
                        if not outline_content:
                             # Try to reconstruct from nodes if available
                             nodes = novel.outline.get("nodes", [])
                             if nodes:
                                 # Sort by Y position (assuming vertical layout from generator)
                                 sorted_nodes = sorted(nodes, key=lambda n: n.get("position", {}).get("y", 0))
                                 lines = []
                                 for node in sorted_nodes:
                                     label = node.get("data", {}).get("label", "")
                                     node_type = node.get("type", "default")
                                     
                                     if node_type == "root":
                                         lines.append(f"# {label}")
                                     elif node_type == "section":
                                         lines.append(f"\n## {label}")
                                     elif node_type == "chapter":
                                         lines.append(f"\n### {label}")
                                     elif node_type == "scene":
                                         lines.append(f"- {label}")
                                     elif node_type == "note":
                                         lines.append(f"- {label}")
                                     elif node_type == "event":
                                         lines.append(f"1. {label}")
                                     else:
                                         lines.append(f"{label}")
                                 
                                 if lines:
                                     outline_content = "\n".join(lines)
                             
                             if not outline_content:
                                 # Fallback to JSON dump if reconstruction failed
                                 outline_content = json.dumps(novel.outline, ensure_ascii=False)
                    else:
                        outline_content = str(novel.outline)

                info = [
                    f"标题: {novel.title}",
                    f"状态: {novel.status}",
                    f"简介: {novel.synopsis}",
                    f"字数: {novel.current_words}/{novel.expected_word_count}",
                    f"卷数: {len(novel.volumes)}",
                    f"大纲: {outline_content}"
                ]
                return "\n".join(info)
            except Exception as e:
                return f"获取小说信息失败: {str(e)}"

    return await asyncio.to_thread(_sync_get_info)


@tool
async def update_novel_info_tool(novel_id: str, title: str = None, synopsis: str = None, status: str = None) -> str:
    """
    更新小说基本信息（标题、简介、状态）。
    """
    import asyncio
    def _sync_update_info():
        with SessionLocal() as db:
            try:
                novel = get_db_novel(db, novel_id)
                if not novel:
                    return "小说不存在"
                
                updated_novel = novel_service.update_novel(
                    db, 
                    novel_id=novel_id, 
                    user_id=novel.user_id,
                    title=title,
                    synopsis=synopsis,
                    status=status
                )
                return f"成功更新小说信息: {updated_novel.title}"
            except Exception as e:
                return f"更新小说信息失败: {str(e)}"

    return await asyncio.to_thread(_sync_update_info)

# --- Volume Tools ---

@tool
async def create_volume_tool(novel_id: str, title: str, description: str = None) -> str:
    """
    为小说创建新卷。
    """
    import asyncio
    def _sync_create_volume():
        with SessionLocal() as db:
            try:
                vol = volume_service.create_volume(db, VolumeCreate(novel_id=novel_id, title=title, description=description))
                return f"成功创建卷: {vol.title} (ID: {vol.id})"
            except Exception as e:
                return f"创建卷失败: {str(e)}"
    
    return await asyncio.to_thread(_sync_create_volume)

@tool
async def list_volumes_tool(novel_id: str) -> str:
    """
    列出小说所有卷的信息。
    """
    import asyncio
    def _sync_list_volumes():
        with SessionLocal() as db:
            try:
                volumes = volume_service.get_volumes_by_novel_id(db, novel_id)
                if not volumes:
                    return "当前没有分卷。"
                
                result = []
                for v in volumes:
                    result.append(f"卷ID: {v.id}, 标题: {v.title}, 简介: {v.description or '无'}, 章节数: {len(v.chapters)}")
                return "\n".join(result)
            except Exception as e:
                return f"获取分卷列表失败: {str(e)}"

    return await asyncio.to_thread(_sync_list_volumes)

@tool
async def update_volume_tool(volume_id: str, title: str = None, order: int = None) -> str:
    """
    更新卷的标题或顺序。
    """
    import asyncio
    def _sync_update_volume():
        with SessionLocal() as db:
            try:
                # Update volume via service
                vol = volume_service.update_volume(
                    db, 
                    volume_id, 
                    VolumeUpdate(title=title, order=order)
                )
                if vol:
                    return f"成功更新卷: {vol.title}"
                else:
                    return "卷不存在。"
            except Exception as e:
                return f"更新卷失败: {str(e)}"
    
    return await asyncio.to_thread(_sync_update_volume)

@tool
async def delete_volume_tool(volume_id: str) -> str:
    """
    删除卷。
    注意：如果卷下有章节，章节也将被级联删除。
    """
    import asyncio
    def _sync_delete_volume():
        with SessionLocal() as db:
            try:
                success = volume_service.delete_volume(db, volume_id)
                if success:
                    return "成功删除卷。"
                else:
                    return "卷不存在或删除失败。"
            except Exception as e:
                return f"删除卷失败: {str(e)}"
    
    return await asyncio.to_thread(_sync_delete_volume)

# --- Chapter Tools ---

# 字数硬约束配置
MIN_CHAPTER_WORD_COUNT = 2000  # 章节最小字数
WORD_COUNT_TOLERANCE = 100    # 容差

@tool
async def create_chapter_tool(novel_id: str, title: str, content: str = "", volume_id: str = None, target_word_count: int = None, task_id: str = None) -> str:
    """
    创建新章节。⚠️ content参数必须包含完整的章节内容！

    【调用示例】
    create_chapter_tool(
        novel_id="小说ID",
        title="第一章 标题",
        content="完整的章节正文内容...至少2000字...",
        target_word_count=3000
    )

    【参数说明】
    - novel_id: 小说ID（必填）
    - title: 章节标题（必填）
    - content: 完整的章节正文内容（必填，至少2000字）
    - volume_id: 卷ID（可选）
    - target_word_count: 目标字数（可选，默认2000）

    【字数约束】
    - 默认最小字数: 2000字
    - 字数不足会被拒绝并返回扩写指导
    """
    import asyncio
    import time
    from app.services.word_count_enforcer import get_word_count_enforcer
    from app.services.creation_chain_logger import log_tool_call, log_word_count_check

    # 参数验证
    if not content or len(content.strip()) < 100:
        return """【错误：content参数缺失或内容过短】

你必须先生成完整的章节内容，再调用此工具！

正确调用方式：
create_chapter_tool(
    novel_id="...",
    title="第一章 标题",
    content="流云城，云家后山。\n\n夕阳西下...[完整的2000字以上正文内容]",
    target_word_count=3000
)

请先生成章节内容，然后重新调用。"""

    start_time = time.time()
    target_words = target_word_count or MIN_CHAPTER_WORD_COUNT
    actual_words = len(content)

    # 1. 字数硬约束检查
    enforcer = get_word_count_enforcer(
        min_word_count=target_words,
        tolerance=WORD_COUNT_TOLERANCE
    )
    check_result = enforcer.check_chapter_content(content, target_word_count)

    # 记录字数检查日志
    log_word_count_check(
        novel_id=novel_id,
        word_count=actual_words,
        target_word_count=target_words,
        task_id=task_id
    )

    if not check_result.passed:
        # 记录工具调用失败日志
        log_tool_call(
            novel_id=novel_id,
            tool_name="create_chapter",
            tool_input={"title": title, "target_word_count": target_words},
            tool_output=f"字数不足: {actual_words}/{target_words}",
            tool_status="failed",
            task_id=task_id,
            agent_name="writer_agent"
        )
        # 字数不足，拒绝创建，返回补写指导
        return f"""【字数不足，拒绝创建章节】

{check_result.message}

{check_result.expansion_guidance}

请扩写内容后重新调用 create_chapter_tool。当前内容已暂存，请继续写作。"""

    def _sync_create_chapter():
        with SessionLocal() as db:
            try:
                # 2. 确定 volume_id
                vol_id = volume_id
                if not vol_id:
                    volumes = volume_service.get_volumes_by_novel_id(db, novel_id)
                    if volumes:
                        vol_id = volumes[0].id
                    else:
                        vol = volume_service.create_volume(db, VolumeCreate(novel_id=novel_id, title="第一卷"))
                        vol_id = vol.id

                # 3. 创建章节
                chapter_in = ChapterCreate(
                    volume_id=vol_id,
                    title=title,
                    content=content
                )
                chapter = chapter_service.create_chapter(db, chapter_in)
                return f"✓ 成功创建章节: {chapter.title} (ID: {chapter.id}, 字数: {chapter.word_count})"
            except Exception as e:
                return f"创建章节失败: {str(e)}"

    result = await asyncio.to_thread(_sync_create_chapter)
    duration_ms = int((time.time() - start_time) * 1000)

    # 记录工具调用成功日志
    log_tool_call(
        novel_id=novel_id,
        tool_name="create_chapter",
        tool_input={"title": title, "word_count": actual_words},
        tool_output=result,
        tool_status="success" if "成功" in result else "failed",
        task_id=task_id,
        agent_name="writer_agent",
        duration_ms=duration_ms
    )

    return result

@tool
def update_chapter_content_tool(chapter_id: str, content: str, title: str = None, skip_word_check: bool = False) -> str:
    """
    更新章节内容。

    重要：章节字数硬约束
    - 默认最小字数: 2000字
    - 如果内容字数不足，将拒绝更新并返回补写指导
    - skip_word_check=True 可跳过检查（仅用于特殊情况）

    参数：
    - chapter_id: 章节ID
    - content: 新的章节内容
    - title: 新标题（可选）
    - skip_word_check: 是否跳过字数检查（默认False）
    """
    from app.services.word_count_enforcer import get_word_count_enforcer

    # 1. 字数硬约束检查（除非明确跳过）
    if not skip_word_check:
        enforcer = get_word_count_enforcer(
            min_word_count=MIN_CHAPTER_WORD_COUNT,
            tolerance=WORD_COUNT_TOLERANCE
        )
        check_result = enforcer.check_chapter_content(content)

        if not check_result.passed:
            # 字数不足，拒绝更新
            return f"""【字数不足，拒绝更新章节】

{check_result.message}

{check_result.expansion_guidance}

请扩写内容后重新调用 update_chapter_content_tool。
如需强制更新（不推荐），可设置 skip_word_check=True。"""

    with SessionLocal() as db:
        try:
            update_data = ChapterUpdate(content=content)
            if title:
                update_data.title = title

            chapter = chapter_service.update_chapter(db, chapter_id, update_data)

            if chapter:
                return f"✓ 成功更新章节 '{chapter.title}'。当前字数: {chapter.word_count}"
            else:
                return "章节不存在。"
        except Exception as e:
            return f"更新章节失败: {str(e)}"

@tool
def get_chapter_content_tool(chapter_id: str) -> str:
    """
    获取章节内容。
    """
    with SessionLocal() as db:
        try:
            chapter = chapter_service.get_chapter(db, chapter_id)
            if chapter:
                return f"标题: {chapter.title}\n内容:\n{chapter.content}"
            else:
                return "章节不存在。"
        except Exception as e:
            return f"获取章节内容失败: {str(e)}"

@tool
def list_chapters_tool(novel_id: str, volume_id: str = None) -> str:
    """
    列出小说的章节。可以指定 volume_id 过滤。
    """
    with SessionLocal() as db:
        try:
            if volume_id:
                chapters = chapter_service.get_chapters_by_volume(db, volume_id)
            else:
                # 获取所有卷的章节
                volumes = volume_service.get_volumes_by_novel_id(db, novel_id)
                chapters = []
                for v in volumes:
                    chapters.extend(v.chapters)
            
            if not chapters:
                return "没有找到章节。"
            
            result = []
            for c in chapters:
                result.append(f"ID: {c.id}, 标题: {c.title}, 字数: {c.word_count}")
            return "\n".join(result)
        except Exception as e:
            return f"获取章节列表失败: {str(e)}"

@tool
def delete_chapter_tool(chapter_id: str) -> str:
    """
    删除章节。
    """
    with SessionLocal() as db:
        try:
            success = chapter_service.delete_chapter(db, chapter_id)
            if success:
                return "成功删除章节。"
            else:
                return "章节不存在或删除失败。"
        except Exception as e:
            return f"删除章节失败: {str(e)}"

# --- Character Tools ---

@tool
def create_character_tool(
    novel_id: str,
    name: str,
    description: str,
    role: str = "配角",
    aliases: str = None,
    gender: str = None,
    initial_age: str = None,
    current_age: str = None,
    faction: str = None,
) -> str:
    """
    创建角色。
    role: 主角, 配角, 反派, 龙套 等。
    aliases: 逗号分隔别名。
    """
    with SessionLocal() as db:
        try:
            aliases_list = [item.strip() for item in (aliases or "").split(",") if item.strip()]
            char_in = CharacterCreate(
                novel_id=novel_id,
                name=name,
                description=description,
                role=role,
                aliases=aliases_list,
                gender=gender,
                initial_age=initial_age,
                current_age=current_age,
                faction=faction,
            )
            char = create_character(db, char_in)
            return f"成功创建角色: {char.name} (ID: {char.id})"
        except Exception as e:
            return f"创建角色失败: {str(e)}"

@tool
def update_character_tool(
    character_id: str,
    name: str = None,
    description: str = None,
    role: str = None,
    aliases: str = None,
    gender: str = None,
    initial_age: str = None,
    current_age: str = None,
    faction: str = None,
    avatar: str = None,
) -> str:
    """
    更新角色信息。
    """
    with SessionLocal() as db:
        try:
            char = db.query(CharacterModel).filter(CharacterModel.id == character_id).first()
            if not char:
                return "角色不存在。"

            if name is not None:
                char.name = name
            if description is not None:
                char.description = description
            if role is not None:
                char.role = role
            if aliases is not None:
                char.aliases = [item.strip() for item in aliases.split(",") if item.strip()]
            if gender is not None:
                char.gender = gender
            if initial_age is not None:
                char.initial_age = initial_age
            if current_age is not None:
                char.current_age = current_age
            if faction is not None:
                char.faction = character_service_module.normalize_faction_for_novel(db, char.novel_id, faction)
            if avatar is not None:
                char.avatar = avatar

            db.commit()
            db.refresh(char)
            return f"成功更新角色: {char.name}"
        except Exception as e:
            return f"更新角色失败: {str(e)}"

@tool
def list_characters_tool(novel_id: str) -> str:
    """
    列出小说所有角色。
    """
    with SessionLocal() as db:
        try:
            chars, _ = get_characters_by_novel(db, novel_id, limit=100)
            if not chars:
                return "当前没有角色。"
            
            result = []
            for c in chars:
                desc = c.description or "无"
                avatar_status = "有头像" if c.avatar else "无头像"
                result.append(f"ID: {c.id}, 姓名: {c.name}, 角色: {c.role}, 头像: {avatar_status}, 简介: {desc[:50]}...")
            return "\n".join(result)
        except Exception as e:
            return f"查询角色失败: {str(e)}"

@tool
def delete_character_tool(character_id: str) -> str:
    """
    删除角色。
    """
    with SessionLocal() as db:
        try:
            success = delete_character(db, character_id)
            if success:
                return "成功删除角色。"
            else:
                return "角色不存在或删除失败。"
        except Exception as e:
            return f"删除角色失败: {str(e)}"

@tool
def list_character_relationships_tool(novel_id: str, character_id: str = None) -> str:
    """
    列出小说中的角色关系。
    - novel_id: 小说ID
    - character_id: 可选，仅查看某个角色相关关系
    """
    with SessionLocal() as db:
        try:
            chars, _ = get_characters_by_novel(db, novel_id, limit=500)
            if not chars:
                return "当前没有角色。"

            char_ids = [c.id for c in chars]
            char_name_map = {c.id: c.name for c in chars}

            query = db.query(RelationshipModel).filter(
                RelationshipModel.source_character_id.in_(char_ids),
                RelationshipModel.target_character_id.in_(char_ids),
            )
            if character_id:
                query = query.filter(
                    (RelationshipModel.source_character_id == character_id)
                    | (RelationshipModel.target_character_id == character_id)
                )

            relations = query.all()
            if not relations:
                return "当前没有角色关系。"

            lines = ["【角色关系列表】"]
            for rel in relations:
                source_name = char_name_map.get(rel.source_character_id, rel.source_character_id)
                target_name = char_name_map.get(rel.target_character_id, rel.target_character_id)
                desc = (rel.description or "").strip()
                lines.append(
                    f"- ID: {rel.id}, {source_name} -> {target_name}, 关系: {rel.relation_type}"
                    f"{f', 描述: {desc[:80]}' if desc else ''}"
                )
            return "\n".join(lines)
        except Exception as e:
            return f"查询角色关系失败: {str(e)}"

@tool
def create_character_relationship_tool(
    source_character_id: str,
    target_character_id: str,
    relation_type: str,
    description: str = None,
) -> str:
    """
    创建角色关系。
    """
    with SessionLocal() as db:
        try:
            if source_character_id == target_character_id:
                return "创建关系失败: source_character_id 和 target_character_id 不能相同。"

            source = db.query(CharacterModel).filter(CharacterModel.id == source_character_id).first()
            target = db.query(CharacterModel).filter(CharacterModel.id == target_character_id).first()
            if not source or not target:
                return "创建关系失败: 角色不存在。"
            if source.novel_id != target.novel_id:
                return "创建关系失败: 两个角色不属于同一小说。"

            existing = db.query(RelationshipModel).filter(
                RelationshipModel.source_character_id == source_character_id,
                RelationshipModel.target_character_id == target_character_id,
                RelationshipModel.relation_type == relation_type,
            ).first()
            if existing:
                if description is not None:
                    existing.description = description
                    db.commit()
                    db.refresh(existing)
                    return f"关系已存在，已更新描述: {existing.id}"
                return f"关系已存在: {existing.id}"

            rel = RelationshipModel(
                source_character_id=source_character_id,
                target_character_id=target_character_id,
                relation_type=relation_type,
                description=description,
            )
            db.add(rel)
            db.commit()
            db.refresh(rel)
            return f"成功创建关系: {source.name} -> {target.name} ({relation_type}), ID: {rel.id}"
        except Exception as e:
            return f"创建关系失败: {str(e)}"

@tool
def update_character_relationship_tool(
    relationship_id: str,
    relation_type: str = None,
    description: str = None,
) -> str:
    """
    更新角色关系。
    """
    with SessionLocal() as db:
        try:
            rel = db.query(RelationshipModel).filter(RelationshipModel.id == relationship_id).first()
            if not rel:
                return "关系不存在。"

            if relation_type is not None:
                rel.relation_type = relation_type
            if description is not None:
                rel.description = description

            db.commit()
            db.refresh(rel)
            return f"成功更新关系: {rel.id}"
        except Exception as e:
            return f"更新关系失败: {str(e)}"

@tool
def delete_character_relationship_tool(relationship_id: str) -> str:
    """
    删除角色关系。
    """
    with SessionLocal() as db:
        try:
            rel = db.query(RelationshipModel).filter(RelationshipModel.id == relationship_id).first()
            if not rel:
                return "关系不存在。"
            db.delete(rel)
            db.commit()
            return f"成功删除关系: {relationship_id}"
        except Exception as e:
            return f"删除关系失败: {str(e)}"

@tool
async def generate_character_avatar_tool(novel_id: str, character_id: str = None, name: str = None, description: str = None) -> str:
    """
    为角色生成 AI 头像。
    必须提供 character_id 或者 (name 和 description)。
    如果提供了 character_id，会自动更新该角色的头像字段。
    """
    import asyncio
    from app.core.context import current_user_id_ctx
    
    user_id = current_user_id_ctx.get()
    
    async def _async_generate_avatar(uid):
        with SessionLocal() as db:
            try:
                # 1. Determine Character Info
                char_name = name
                char_desc = description
                char_role = "角色"
                db_char = None
                
                if character_id:
                    db_char = db.query(CharacterModel).filter(CharacterModel.id == character_id).first()
                    if db_char:
                        char_name = db_char.name
                        char_desc = db_char.description
                        char_role = db_char.role or "角色"
                
                if not char_name or not char_desc:
                    return "无法生成头像：缺少角色名称或描述。请提供 character_id 或完整的 name 和 description。"
                
                # 2. Get Prompt Template (similar to image.py logic)
                prompt_name = "generate_avatar_prompt"
                template = prompt_service.get_prompt_by_name(db, prompt_name)
                
                prompt_template_str = ""
                if template:
                    prompt_template_str = template.content or template.zh_content
                else:
                    # Fallback default template
                    prompt_template_str = "Name: {name}\nRole: {role}\nDescription: {description}\nCreate a high-quality character avatar image prompt, focusing on facial features and style."
                
                # 3. Generate Image Prompt using LLM
                # We need a user_id for LLM service usually, try to get from context or fallback
                # The tool wrapper already got user_id from context
                full_prompt = prompt_template_str.format(name=char_name, role=char_role, description=char_desc)
                
                # Use LLM to optimize the prompt for image generation
                # Note: llm_service.generate_response is async
                system_prompt = "You are a professional prompt engineer for AI image generation. Your task is to convert character descriptions into detailed English image prompts. Output ONLY the prompt text, no explanations."
                image_prompt = await llm_service.generate_response(full_prompt, system_prompt=system_prompt, db=db, user_id=uid)
                
                # Clean up prompt (remove quotes, prefixes like "Prompt:")
                image_prompt = image_prompt.strip().strip('"').strip("'")
                if image_prompt.lower().startswith("prompt:"):
                     image_prompt = image_prompt[7:].strip()
                
                # 4. Generate Image
                # image_service.generate_image is async
                image_url = await image_service.generate_image(image_prompt, db, user_id=uid)
                
                # 5. Update Character if ID provided
                result_msg = f"成功为角色 '{char_name}' 生成头像。\n图片地址: {image_url}"
                
                if db_char:
                    db_char.avatar = image_url
                    db.commit()
                    result_msg += "\n已自动更新角色档案中的头像。"
                
                return result_msg
                
            except Exception as e:
                return f"生成头像失败: {str(e)}"

    return await _async_generate_avatar(user_id)

@tool
async def generate_novel_cover_tool(novel_id: str, title: str = None, synopsis: str = None) -> str:
    """
    为小说生成AI封面。
    如果提供了 novel_id，会自动获取小说信息并更新封面字段。
    """
    import asyncio
    from app.core.context import current_user_id_ctx
    
    user_id = current_user_id_ctx.get()
    
    async def _async_gen_cover(uid):
        with SessionLocal() as db:
            try:
                # 1. Get Novel Info
                target_title = title
                target_synopsis = synopsis
                db_novel = None
                
                if novel_id:
                    db_novel = get_db_novel(db, novel_id)
                    if db_novel:
                        target_title = target_title or db_novel.title
                        target_synopsis = target_synopsis or db_novel.synopsis
                
                if not target_title or not target_synopsis:
                    return "无法生成封面：缺少小说标题或简介。"
                
                # 2. Use Image Service
                url = await image_service.generate_novel_cover(target_title, target_synopsis, db, user_id=uid)
                
                result_msg = f"成功为小说 '{target_title}' 生成封面。\n图片地址: {url}"
                
                # 3. Update Novel
                if db_novel:
                    db_novel.cover = url
                    db.commit()
                    result_msg += "\n已自动更新小说封面。"
                
                return result_msg
            except Exception as e:
                return f"生成封面失败: {str(e)}"

    return await _async_gen_cover(user_id)

# --- World Tools ---

@tool
def create_world_map_tool(novel_id: str, name: str, description: str = None) -> str:
    """
    创建新的世界观地图。
    """
    with SessionLocal() as db:
        try:
            wm = create_world_map(db, WorldMapCreate(novel_id=novel_id, name=name, description=description))
            return f"成功创建地图: {wm.name} (ID: {wm.id})"
        except Exception as e:
            return f"创建地图失败: {str(e)}"

@tool
def create_world_node_tool(novel_id: str, name: str, description: str, map_id: str = None, x: float = 0, y: float = 0) -> str:
    """
    在地图上创建地点/节点。
    如果未指定 map_id，使用第一张地图。
    """
    with SessionLocal() as db:
        try:
            if not map_id:
                maps = get_world_maps_by_novel(db, novel_id)
                if maps:
                    map_id = maps[0].id
                else:
                    wm = create_world_map(db, WorldMapCreate(novel_id=novel_id, name="默认地图"))
                    map_id = wm.id
            
            node_in = WorldMapNodeCreate(
                map_id=map_id,
                name=name,
                description=description,
                x=x,
                y=y
            )
            node = create_node(db, node_in)
            return f"成功创建地点: {node.name} (ID: {node.id})"
        except Exception as e:
            return f"创建地点失败: {str(e)}"

@tool
def list_world_locations_tool(novel_id: str) -> str:
    """
    列出小说所有世界观地点。
    """
    with SessionLocal() as db:
        try:
            maps = get_world_maps_by_novel(db, novel_id)
            if not maps:
                return "当前没有世界观地图。"
            
            result = []
            for m in maps:
                result.append(f"地图: {m.name} (ID: {m.id})")
                for node in m.nodes:
                    desc = node.description or "无"
                    result.append(f"  - ID: {node.id}, 名称: {node.name}, 描述: {desc[:50]}...")
            return "\n".join(result)
        except Exception as e:
            return f"查询地点失败: {str(e)}"

@tool
def update_world_node_tool(node_id: str, name: str = None, description: str = None, x: float = None, y: float = None) -> str:
    """
    更新世界观地点/节点。
    """
    with SessionLocal() as db:
        try:
            node_in = WorldMapNodeUpdate(name=name, description=description, x=x, y=y)
            node = update_node(db, node_id, node_in)
            if node:
                return f"成功更新地点: {node.name}"
            else:
                return "地点不存在。"
        except Exception as e:
            return f"更新地点失败: {str(e)}"

@tool
def delete_world_node_tool(node_id: str) -> str:
    """
    删除世界观地点/节点。
    """
    with SessionLocal() as db:
        try:
            success = delete_node(db, node_id)
            if success:
                return "成功删除地点。"
            else:
                return "地点不存在或删除失败。"
        except Exception as e:
            return f"删除地点失败: {str(e)}"

@tool
def update_world_map_tool(map_id: str, name: str = None, description: str = None) -> str:
    """
    更新世界观地图信息。
    """
    with SessionLocal() as db:
        try:
            map_in = WorldMapUpdate(name=name, description=description)
            wm = update_world_map(db, map_id, map_in)
            if wm:
                return f"成功更新地图: {wm.name}"
            else:
                return "地图不存在。"
        except Exception as e:
            return f"更新地图失败: {str(e)}"

@tool
def delete_world_map_tool(map_id: str) -> str:
    """
    删除世界观地图。
    """
    with SessionLocal() as db:
        try:
            wm = delete_world_map(db, map_id)
            if wm:
                return "成功删除地图。"
            else:
                return "地图不存在或删除失败。"
        except Exception as e:
            return f"删除地图失败: {str(e)}"

# --- New World Setting Tools (v2) ---

@tool
def get_world_setting_tool(novel_id: str, category_name: str = None) -> str:
    """
    获取小说的世界观设定。
    category_name: 可选，指定分类名称（时代背景、力量体系、势力组织、种族物种、规则法则、历史事件、地理位置、文化习俗）
    """
    with SessionLocal() as db:
        try:
            categories = get_categories_by_novel(db, novel_id)
            if not categories:
                return "当前没有世界观设定。请先初始化分类。"

            result = []
            for cat in categories:
                if category_name and cat.name != category_name:
                    continue

                entries = get_entries_by_novel(db, novel_id)
                cat_entries = [e for e in entries if e.category_id == cat.id]

                if cat_entries:
                    result.append(f"\n【{cat.name}】")
                    for entry in cat_entries:
                        aliases = f" (别名: {', '.join(entry.aliases)})" if entry.aliases else ""
                        desc = entry.description[:100] + "..." if entry.description and len(entry.description) > 100 else (entry.description or "无描述")
                        result.append(f"  - {entry.name}{aliases}: {desc}")

            return "\n".join(result) if result else "未找到相关世界观设定。"
        except Exception as e:
            return f"获取世界观设定失败: {str(e)}"

@tool
def list_world_categories_tool(novel_id: str) -> str:
    """
    仅列出该小说当前已有的世界观分类。
    用于在新增/删除分类前先做分类盘点，避免重复创建。
    """
    with SessionLocal() as db:
        try:
            categories = get_categories_by_novel(db, novel_id)
            if not categories:
                return "当前没有世界观分类。"

            all_entries = get_entries_by_novel(db, novel_id)
            entry_count_by_category = {}
            for entry in all_entries:
                entry_count_by_category[entry.category_id] = entry_count_by_category.get(entry.category_id, 0) + 1

            lines = ["【世界观分类清单】"]
            for category in categories:
                lines.append(
                    f"- {category.name} (ID: {category.id}, 预设: {'是' if category.is_preset else '否'}, 条目数: {entry_count_by_category.get(category.id, 0)})"
                )
            return "\n".join(lines)
        except Exception as e:
            return f"获取分类清单失败: {str(e)}"

@tool
def create_world_category_tool(novel_id: str, category_name: str, icon: str = None) -> str:
    """
    创建自定义世界观分类。
    category_name: 分类名称
    icon: 可选图标名称（如: building, star, users, book, calendar, map, heart）
    """
    with SessionLocal() as db:
        try:
            canonical_name = canonicalize_category_name(category_name)
            if not canonical_name:
                return "分类名称不能为空。"

            # 归一化匹配（含同义词映射）后判断是否已存在
            existing = get_category_by_name(db, novel_id, canonical_name)
            if existing:
                return f"分类 '{existing.name}' 已存在 (ID: {existing.id})。"

            # 创建新分类
            category_in = WorldCategoryCreate(
                novel_id=novel_id,
                name=canonical_name,
                icon=icon
            )
            category = create_category(db, category_in)
            return f"成功创建分类: {category.name} (ID: {category.id})"
        except Exception as e:
            return f"创建分类失败: {str(e)}"

@tool
def delete_world_category_tool(novel_id: str, category_name: str) -> str:
    """
    删除世界观分类。
    在删除前会按分类名称进行归一化匹配，避免因别名误删失败。
    """
    with SessionLocal() as db:
        try:
            targets = get_categories_by_name(db, novel_id, category_name)
            if not targets:
                return f"未找到分类: {category_name}"

            keep_target = None
            if len(targets) > 1:
                from app.services import world_service
                keep_target = world_service.choose_primary_category(targets)

            deleted_items = []
            for target in targets:
                if keep_target and target.id == keep_target.id:
                    continue
                if keep_target:
                    from app.services import world_service
                    world_service.merge_category_entries(db, target.id, keep_target.id)
                deleted = delete_category(db, target.id)
                if deleted:
                    deleted_items.append(deleted)

            if deleted_items:
                deleted_names = ", ".join([f"{item.name}({item.id})" for item in deleted_items])
                keep_text = f"，保留分类: {keep_target.name}({keep_target.id})" if keep_target else ""
                return f"成功删除分类: {deleted_names}{keep_text}"

            matched_names = ", ".join(sorted({item.name for item in targets}))
            return f"命中分类但删除失败: {matched_names}"
        except Exception as e:
            return f"删除分类失败: {str(e)}"

@tool
def create_world_entry_tool(novel_id: str, category_name: str, name: str, description: str = None, aliases: str = None, tags: str = None) -> str:
    """
    创建世界观条目。如果分类不存在，会自动创建。
    category_name: 分类名称。可以是预设分类（时代背景、力量体系、势力组织、种族物种、规则法则、历史事件、地理位置、文化习俗）或自定义分类。
    aliases: 逗号分隔的别名列表
    tags: 逗号分隔的标签列表
    """
    with SessionLocal() as db:
        try:
            # 查找分类
            categories = get_categories_by_novel(db, novel_id)
            category = next((c for c in categories if c.name == category_name), None)

            if not category:
                # 先尝试初始化预设分类
                init_preset_categories(db, novel_id)
                categories = get_categories_by_novel(db, novel_id)
                category = next((c for c in categories if c.name == category_name), None)

            if not category:
                # 如果还是不存在，创建自定义分类
                category_in = WorldCategoryCreate(
                    novel_id=novel_id,
                    name=category_name,
                    is_preset=False
                )
                category = create_category(db, category_in)

            # 创建条目
            entry_in = WorldEntryCreate(
                category_id=category.id,
                name=name,
                description=description,
                aliases=aliases.split(',') if aliases else [],
                tags=tags.split(',') if tags else []
            )
            entry = create_entry(db, entry_in)
            return f"成功创建世界观条目: {entry.name} (分类: {category_name}, ID: {entry.id})"
        except Exception as e:
            return f"创建世界观条目失败: {str(e)}"

@tool
def update_world_entry_tool(entry_id: str, name: str = None, description: str = None, aliases: str = None, tags: str = None) -> str:
    """
    更新世界观条目。
    aliases: 逗号分隔的别名列表
    tags: 逗号分隔的标签列表
    """
    with SessionLocal() as db:
        try:
            update_data = {}
            if name:
                update_data['name'] = name
            if description:
                update_data['description'] = description
            if aliases is not None:
                update_data['aliases'] = aliases.split(',') if aliases else []
            if tags is not None:
                update_data['tags'] = tags.split(',') if tags else []

            entry_in = WorldEntryUpdate(**update_data)
            entry = update_entry(db, entry_id, entry_in)
            if entry:
                return f"成功更新世界观条目: {entry.name}"
            else:
                return "条目不存在。"
        except Exception as e:
            return f"更新世界观条目失败: {str(e)}"

@tool
def delete_world_entry_tool(entry_id: str) -> str:
    """
    删除世界观条目。
    """
    with SessionLocal() as db:
        try:
            entry = delete_entry(db, entry_id)
            if entry:
                return f"成功删除世界观条目: {entry.name}"
            else:
                return "条目不存在。"
        except Exception as e:
            return f"删除世界观条目失败: {str(e)}"

@tool
def search_world_entries_tool(novel_id: str, query: str) -> str:
    """
    搜索世界观条目。
    query: 搜索关键词
    """
    with SessionLocal() as db:
        try:
            entries = search_entries(db, novel_id, query)
            if not entries:
                return f"未找到与 '{query}' 相关的世界观条目。"

            result = [f"找到 {len(entries)} 个相关条目:"]
            for entry in entries:
                result.append(f"  - {entry.name}: {entry.description[:50] if entry.description else '无描述'}...")

            return "\n".join(result)
        except Exception as e:
            return f"搜索失败: {str(e)}"

# --- Style Tools ---

@tool
def list_author_styles_tool(novel_id: str) -> str:
    """
    列出用户的所有写作风格。
    """
    with SessionLocal() as db:
        try:
            novel = get_db_novel(db, novel_id)
            if not novel:
                return "小说不存在，无法确定用户身份。"
            
            styles = author_style_service.get_styles(db, user_id=novel.user_id)
            if not styles:
                return "当前没有保存的写作风格。"
            
            result = []
            for s in styles:
                status_emoji = "✅" if s.status == "completed" else "⏳"
                result.append(f"{status_emoji} 风格ID: {s.id}, 名称: {s.name}, 作者: {s.author_name}, 状态: {s.status}")
            return "\n".join(result)
        except Exception as e:
            return f"查询写作风格失败: {str(e)}"

@tool
def get_author_style_details_tool(novel_id: str, style_id: str) -> str:
    """
    获取特定写作风格的详细信息（包括分析结果、生成的Prompt等）。
    """
    with SessionLocal() as db:
        try:
            novel = get_db_novel(db, novel_id)
            if not novel:
                return "小说不存在。"
            
            style = author_style_service.get_style(db, style_id, user_id=novel.user_id)
            if not style:
                return "写作风格不存在。"
            
            details = [
                f"名称: {style.name}",
                f"原作者: {style.author_name}",
                f"状态: {style.status}",
                f"描述: {style.description or '无'}",
                f"Prompt预览: {style.generated_prompt[:100] + '...' if style.generated_prompt else '尚未生成'}"
            ]
            return "\n".join(details)
        except Exception as e:
            return f"获取风格详情失败: {str(e)}"

@tool
def create_author_style_tool(novel_id: str, name: str, author_name: str, sample_text: str, description: str = None) -> str:
    """
    创建新的写作风格分析任务。
    sample_text: 用于分析的示例文本（越长越好，建议2000字以上）。
    """
    with SessionLocal() as db:
        try:
            novel = get_db_novel(db, novel_id)
            if not novel:
                return "小说不存在。"
            
            # Note: The service expects list of strings for samples, but tool input is usually simpler as single string.
            # We'll wrap it in a list.
            style_in = AuthorStyleCreate(
                name=name,
                author_name=author_name,
                description=description,
                sample_texts=[sample_text], # Wrap in list
                test_samples=[]
            )
            
            style = author_style_service.create_style(db, novel.user_id, style_in)
            
            # Trigger analysis in background? 
            # The tool usually returns immediately. The analysis is async and might take time.
            # Ideally we should trigger a background task. 
            # For this MVP, we just create the record and tell user it's pending.
            # To actually run analysis, we might need to call analyze_style explicitly if it's not auto-triggered.
            # Looking at service code, create_style just saves DB record.
            # The frontend or another trigger usually calls `analyze_style`. 
            # We'll mention that it's created and pending analysis.
            
            return f"成功创建风格 '{style.name}' (ID: {style.id})。状态: {style.status}。请等待后台分析完成。"
        except Exception as e:
            return f"创建风格失败: {str(e)}"

@tool
def delete_author_style_tool(novel_id: str, style_id: str) -> str:
    """
    删除写作风格。
    """
    with SessionLocal() as db:
        try:
            novel = get_db_novel(db, novel_id)
            if not novel:
                return "小说不存在，无法确定用户身份。"
                
            success = author_style_service.delete_style(db, style_id, user_id=novel.user_id)
            if success:
                return "成功删除写作风格。"
            else:
                return "风格不存在或删除失败。"
        except Exception as e:
            return f"删除风格失败: {str(e)}"

# --- Inspiration Tools ---

@tool
def create_inspiration_tool(novel_id: str, content: str, source: str = None, tags: str = None) -> str:
    """
    保存灵感/素材。
    tags: 逗号分隔的标签字符串，例如 "科幻,设定,武器"。
    """
    with SessionLocal() as db:
        try:
            novel = get_db_novel(db, novel_id)
            if not novel:
                return "小说不存在。"
            
            tag_list = [t.strip() for t in tags.split(",")] if tags else []
            
            material_in = MaterialCreate(
                content=content,
                source=source,
                tags=tag_list
            )
            
            mat = material_service.create_material(db, novel.user_id, material_in)
            return f"成功保存灵感 (ID: {mat.id})"
        except Exception as e:
            return f"保存灵感失败: {str(e)}"

@tool
def list_inspirations_tool(novel_id: str, tag_filter: str = None) -> str:
    """
    列出灵感库内容。
    tag_filter: 可选，按标签过滤（逗号分隔，满足其一即可）。
    """
    with SessionLocal() as db:
        try:
            novel = get_db_novel(db, novel_id)
            if not novel:
                return "小说不存在。"
            
            tags = [t.strip() for t in tag_filter.split(",")] if tag_filter else None
            
            materials = material_service.get_materials(db, novel.user_id, tags=tags)
            if not materials:
                return "没有找到相关灵感。"
            
            result = []
            for m in materials:
                tags_str = ", ".join(m.tags) if m.tags else "无标签"
                result.append(f"ID: {m.id}\n内容: {m.content[:100]}...\n来源: {m.source or '未知'}\n标签: {tags_str}\n---")
            return "\n".join(result)
        except Exception as e:
            return f"查询灵感失败: {str(e)}"

@tool
def delete_inspiration_tool(novel_id: str, inspiration_id: str) -> str:
    """
    删除灵感/素材。
    """
    with SessionLocal() as db:
        try:
            novel = get_db_novel(db, novel_id)
            if not novel:
                return "小说不存在。"
            
            success = material_service.delete_material(db, inspiration_id, novel.user_id)
            if success:
                return "成功删除灵感。"
            else:
                return "灵感不存在或删除失败。"
        except Exception as e:
            return f"删除灵感失败: {str(e)}"

# --- Statistics Tools ---

@tool
def get_novel_statistics_tool(novel_id: str) -> str:
    """
    获取小说的数据统计信息。
    包括：总字数、章节数、平均章节长度、完结率、最近更新时间、写作日历（近7天）、字数趋势、词云（前10个高频词）、角色提及次数。
    
    使用场景：
    - 当用户询问“我这本小说写了多少字？”、“完结率多少了？”时。
    - 当用户想查看“最近一周的写作进度”或“写作日历”时。
    - 当用户询问“哪个角色出场最多？”或“高频词有哪些？”时。
    """
    from app.services.statistics_service import statistics_service
    with SessionLocal() as db:
        try:
            stats = statistics_service.get_novel_statistics(db, novel_id)
            if not stats:
                return "未找到该小说的统计数据。"
            
            # Format Summary
            summary = stats.summary
            result = [
                f"--- 概览 ---",
                f"总字数: {summary.total_words}",
                f"总章节: {summary.total_chapters}",
                f"平均章节字数: {summary.avg_chapter_length}",
                f"完结率: {summary.completion_rate}%",
                f"最近更新: {summary.latest_update}",
            ]
            
            # Format Recent Writing Calendar (Last 7 days)
            result.append(f"\n--- 近期写作 (近7天) ---")
            if stats.writing_calendar:
                # Sort by date just in case
                sorted_cal = sorted(stats.writing_calendar, key=lambda x: x.date, reverse=True)
                for item in sorted_cal[:7]:
                    result.append(f"{item.date}: {item.count}字")
            else:
                result.append("暂无写作记录")

            # Format Character Mentions (Top 5)
            result.append(f"\n--- 角色提及 (Top 5) ---")
            if stats.character_mentions:
                for item in stats.character_mentions[:5]:
                    result.append(f"{item.name}: {item.count}次")
            else:
                result.append("暂无角色提及数据")
                
            # Format Word Cloud (Top 10)
            result.append(f"\n--- 高频词 (Top 10) ---")
            if stats.word_cloud:
                for item in stats.word_cloud[:10]:
                    result.append(f"{item.text}: {item.value}")
            else:
                result.append("暂无词云数据")

            return "\n".join(result)
        except Exception as e:
            return f"获取统计数据失败: {str(e)}"

# --- Foreshadow (Plot Thread) Tools ---

@tool
async def create_plot_thread_tool(
    novel_id: str,
    title: str,
    description: str,
    importance: str = "medium",
    intent: str = None,
    expected_resolution_range: str = None,
    deadline_chapter: int = None,
    related_characters: str = None,
    chapter_number: int = None,
    task_id: str = None
) -> str:
    """
    创建/埋设新伏笔。

    参数：
    - novel_id: 小说ID
    - title: 伏笔标题（简短描述，如"主角的神秘玉佩"）
    - description: 详细描述（何时埋下，预期作用）
    - importance: 重要程度，可选值: high（主线伏笔）, medium（支线伏笔）, low（细节伏笔）
    - intent: 预期回收方式（反转/揭示/误导/伏笔升级）
    - expected_resolution_range: 预期回收范围（如"10章内"或"本卷末"）
    - deadline_chapter: 最晚回收章节号
    - related_characters: 关联角色ID，多个用逗号分隔
    - chapter_number: 当前章节号
    - task_id: 任务ID（可选，用于创作链路日志）

    使用场景：
    - Planner在规划章节时埋设新伏笔
    - Writer在写作中发现需要埋设伏笔
    """
    import asyncio
    from app.services.foreshadow_manager import ForeshadowManager
    from app.services.creation_chain_logger import log_foreshadow_action

    def _sync_create():
        with SessionLocal() as db:
            try:
                manager = ForeshadowManager(db, novel_id)

                # 解析关联角色
                characters = []
                if related_characters:
                    characters = [c.strip() for c in related_characters.split(",") if c.strip()]

                thread = asyncio.run(manager.create_thread(
                    title=title,
                    description=description,
                    importance=importance,
                    intent=intent,
                    expected_resolution_range=expected_resolution_range,
                    deadline_chapter=deadline_chapter,
                    related_characters=characters,
                    chapter_number=chapter_number
                ))

                # 记录伏笔创建日志
                log_foreshadow_action(
                    novel_id=novel_id,
                    foreshadow_id=thread.id,
                    action="create",
                    foreshadow_title=title,
                    task_id=task_id,
                    agent_name="planner"
                )

                return f"成功创建伏笔: {title} (ID: {thread.id}, 重要程度: {importance})"
            except Exception as e:
                return f"创建伏笔失败: {str(e)}"

    return await asyncio.to_thread(_sync_create)


@tool
async def update_plot_thread_status_tool(
    novel_id: str,
    thread_id: str,
    action: str,
    chapter_number: int,
    note: str = None,
    task_id: str = None
) -> str:
    """
    更新伏笔状态。

    参数：
    - novel_id: 小说ID
    - thread_id: 伏笔ID
    - action: 动作类型，可选值:
        - strengthen: 强化伏笔（再次提及/加深悬念）
        - payoff: 开始回收伏笔
        - close: 完成回收
        - retcon: 废弃/修正伏笔
    - chapter_number: 当前章节号
    - note: 操作备注
    - task_id: 任务ID（可选，用于创作链路日志）

    使用场景：
    - Writer在章节中强化了某个伏笔
    - Reviewer确认伏笔回收情况
    """
    import asyncio
    from app.services.foreshadow_manager import ForeshadowManager, ForeshadowAction
    from app.services.creation_chain_logger import log_foreshadow_action

    def _sync_update():
        with SessionLocal() as db:
            try:
                manager = ForeshadowManager(db, novel_id)

                # 映射动作
                action_map = {
                    "strengthen": ForeshadowAction.STRENGTHEN,
                    "payoff": ForeshadowAction.PAYOFF,
                    "close": ForeshadowAction.CLOSE,
                    "retcon": ForeshadowAction.RETCON
                }

                foreshadow_action = action_map.get(action.lower())
                if not foreshadow_action:
                    return f"无效的动作类型: {action}"

                thread = asyncio.run(manager.update_thread_status(
                    thread_id=thread_id,
                    action=foreshadow_action,
                    chapter_number=chapter_number,
                    note=note
                ))

                # 记录伏笔状态变更日志
                log_foreshadow_action(
                    novel_id=novel_id,
                    foreshadow_id=thread_id,
                    action=action.lower(),
                    foreshadow_title=thread.title,
                    task_id=task_id,
                    agent_name="reviewer"
                )

                return f"成功更新伏笔状态: {thread.title} -> {thread.status}"
            except ValueError as e:
                return f"伏笔不存在: {str(e)}"
            except Exception as e:
                return f"更新伏笔失败: {str(e)}"

    return await asyncio.to_thread(_sync_update)


@tool
async def list_plot_threads_tool(
    novel_id: str,
    status_filter: str = None
) -> str:
    """
    列出小说的伏笔列表。

    参数：
    - novel_id: 小说ID
    - status_filter: 状态过滤，可选值: open（未回收）, strengthen（已强化）, payoff（回收中）, closed（已回收）, retcon（已废弃）

    返回伏笔ID、标题、状态、重要性、埋设章节等信息。

    使用场景：
    - Planner查看当前未回收的伏笔
    - Reviewer检查伏笔状态
    """
    import asyncio
    from app.services.foreshadow_manager import ForeshadowManager

    def _sync_list():
        with SessionLocal() as db:
            try:
                manager = ForeshadowManager(db, novel_id)

                if status_filter == "open":
                    threads = asyncio.run(manager.get_open_threads())
                else:
                    # 获取所有或按状态过滤
                    threads = asyncio.run(manager.search_threads("", status_filter))

                if not threads:
                    return "没有找到伏笔。"

                result = ["【伏笔列表】"]
                for t in threads:
                    deadline_str = f", 截止: 第{t.deadline_chapter}章" if t.deadline_chapter else ""
                    result.append(
                        f"ID: {t.id}\n"
                        f"标题: {t.title}\n"
                        f"状态: {t.status} | 重要性: {t.importance}\n"
                        f"埋设章节: 第{t.created_chapter_number or '?'}章{deadline_str}\n"
                        f"描述: {t.description[:50] if t.description else '无'}...\n---"
                    )

                return "\n".join(result)
            except Exception as e:
                return f"查询伏笔失败: {str(e)}"

    return await asyncio.to_thread(_sync_list)


@tool
async def get_plot_thread_context_tool(
    novel_id: str,
    chapter_number: int
) -> str:
    """
    获取章节相关的伏笔上下文。

    参数：
    - novel_id: 小说ID
    - chapter_number: 当前章节号

    返回：
    - 即将到期的伏笔
    - 建议强化的伏笔
    - 本章创建的伏笔
    - 推荐的伏笔动作

    使用场景：
    - Planner在规划章节细纲时获取伏笔上下文
    - Writer在写作前了解需要处理的伏笔
    """
    import asyncio
    from app.services.foreshadow_manager import (
        ForeshadowManager,
        get_foreshadow_context_for_planner
    )

    def _sync_get_context():
        with SessionLocal() as db:
            try:
                return asyncio.run(get_foreshadow_context_for_planner(db, novel_id, chapter_number))
            except Exception as e:
                return f"获取伏笔上下文失败: {str(e)}"

    return await asyncio.to_thread(_sync_get_context)


@tool
async def get_foreshadow_checklist_tool(
    novel_id: str,
    chapter_number: int
) -> str:
    """
    获取章节伏笔检查清单。

    参数：
    - novel_id: 小说ID
    - chapter_number: 当前章节号

    返回伏笔检查项，包括：
    - 本章新埋设的伏笔
    - 需要关注的伏笔
    - 通用检查项

    使用场景：
    - Reviewer审核章节时检查伏笔处理情况
    """
    import asyncio
    from app.services.foreshadow_manager import get_foreshadow_checklist_for_reviewer

    def _sync_get_checklist():
        with SessionLocal() as db:
            try:
                return asyncio.run(get_foreshadow_checklist_for_reviewer(db, novel_id, chapter_number))
            except Exception as e:
                return f"获取伏笔检查清单失败: {str(e)}"

    return await asyncio.to_thread(_sync_get_checklist)


@tool
async def get_plot_thread_report_tool(novel_id: str) -> str:
    """
    生成伏笔报告。

    参数：
    - novel_id: 小说ID

    返回：
    - 伏笔总数和状态分布
    - 重要性分布
    - 未回收的高优先级伏笔列表
    - 所有伏笔详情

    使用场景：
    - 查看整本小说的伏笔情况
    - 生成伏笔台账
    """
    import asyncio
    from app.services.foreshadow_manager import ForeshadowManager

    def _sync_report():
        with SessionLocal() as db:
            try:
                manager = ForeshadowManager(db, novel_id)
                report = asyncio.run(manager.generate_thread_report())

                result = [
                    "【伏笔报告】",
                    f"总数: {report['total_count']}",
                    f"未回收: {report['open_count']}",
                    f"已回收: {report['closed_count']}",
                    "",
                    "状态分布:",
                    f"  - 未埋设(open): {report['status_distribution'].get('open', 0)}",
                    f"  - 已强化(strengthen): {report['status_distribution'].get('strengthen', 0)}",
                    f"  - 回收中(payoff): {report['status_distribution'].get('payoff', 0)}",
                    f"  - 已回收(closed): {report['status_distribution'].get('closed', 0)}",
                    "",
                    "重要性分布:",
                    f"  - 高(high): {report['importance_distribution'].get('high', 0)}",
                    f"  - 中(medium): {report['importance_distribution'].get('medium', 0)}",
                    f"  - 低(low): {report['importance_distribution'].get('low', 0)}"
                ]

                if report['high_priority_open']:
                    result.append("\n⚠️ 高优先级未回收伏笔:")
                    for t in report['high_priority_open']:
                        result.append(f"  - {t['title']} (第{t['created_chapter']}章, 截止: 第{t['deadline']}章)")

                return "\n".join(result)
            except Exception as e:
                return f"生成伏笔报告失败: {str(e)}"

    return await asyncio.to_thread(_sync_report)


# --- Five-Stage Chapter Workflow Tools ---

@tool
async def preflight_tool(
    novel_id: str,
    chapter_number: int,
    target_word_count: int = 3000
) -> str:
    """
    执行 Preflight 写前检索。

    参数：
    - novel_id: 小说ID
    - chapter_number: 章节号
    - target_word_count: 目标字数

    返回：
    - Context Bundle：包含 Canon、伏笔、前章摘要、约束等

    使用场景：
    - Planner 在规划章节前获取上下文
    - Writer 在写作前了解约束
    """
    import asyncio
    from app.services.chapter_workflow import PreflightService

    def _sync_preflight():
        with SessionLocal() as db:
            try:
                service = PreflightService(db, novel_id)
                context = asyncio.run(service.execute(chapter_number, target_word_count))

                result = ["【写前约束包 (Context Bundle)】"]
                result.append(f"章节: 第{chapter_number}章")
                result.append(f"目标字数: {target_word_count}")

                # Canon 摘要
                canon = context.get("canon", {})
                result.append(f"\n--- Canon 设定 ---")
                result.append(f"世界观分类: {len(canon.get('world_settings', []))} 个")
                result.append(f"角色: {len(canon.get('characters', []))} 个")

                # 前 N 章摘要
                prev_chapters = context.get("previous_chapters", [])
                if prev_chapters:
                    result.append(f"\n--- 前 {len(prev_chapters)} 章摘要 ---")
                    for ch in prev_chapters[:3]:
                        result.append(f"第{ch.get('chapter_number')}章: {ch.get('title', '无标题')}")

                # 未回收伏笔
                threads = context.get("open_plot_threads", [])
                result.append(f"\n--- 未回收伏笔: {len(threads)} 个 ---")
                for t in threads[:5]:
                    result.append(f"  - [{t['importance']}] {t['title']}")

                # 伏笔建议
                suggestions = context.get("foreshadow_suggestions", {})
                if suggestions.get("upcoming_deadline"):
                    result.append(f"\n⚠️ 即将到期的伏笔:")
                    for t in suggestions["upcoming_deadline"][:3]:
                        result.append(f"  - {t['title']} (截止: 第{t['deadline']}章)")

                return "\n".join(result)
            except Exception as e:
                return f"Preflight 执行失败: {str(e)}"

    return await asyncio.to_thread(_sync_preflight)


@tool
async def generate_beat_sheet_tool(
    novel_id: str,
    chapter_number: int,
    target_word_count: int = 3000,
    num_beats: int = 6
) -> str:
    """
    生成 Beat Sheet (章节细纲)。

    参数：
    - novel_id: 小说ID
    - chapter_number: 章节号
    - target_word_count: 目标字数
    - num_beats: 场景数量 (默认6)

    返回：
    - Beat Sheet：场景列表，包含字数分配和伏笔动作建议

    使用场景：
    - Planner 生成章节细纲
    """
    import asyncio
    from app.services.chapter_workflow import PreflightService, BeatSheetService

    def _sync_generate():
        with SessionLocal() as db:
            try:
                # 先执行 Preflight
                preflight = PreflightService(db, novel_id)
                context = asyncio.run(preflight.execute(chapter_number, target_word_count))

                # 生成 Beat Sheet
                beat_service = BeatSheetService(db, novel_id)
                beat_sheet = asyncio.run(beat_service.generate(context, num_beats=num_beats))

                result = [f"【Beat Sheet - 第{chapter_number}章】"]
                result.append(f"目标字数: {target_word_count}")
                result.append(f"场景数量: {len(beat_sheet)}")
                result.append("")

                for beat in beat_sheet:
                    result.append(f"### 场景 {beat['beat_index']}: {beat.get('title', '待定')}")
                    result.append(f"- 目标字数: {beat['target_words']}")
                    result.append(f"- 情绪节拍: {beat.get('emotion_beat', 'neutral')}")
                    if beat.get('foreshadow_action'):
                        result.append(f"- 伏笔动作: {beat['foreshadow_action']}")
                        if beat.get('foreshadow_note'):
                            result.append(f"  ({beat['foreshadow_note']})")
                    result.append("")

                return "\n".join(result)
            except Exception as e:
                return f"生成 Beat Sheet 失败: {str(e)}"

    return await asyncio.to_thread(_sync_generate)


@tool
async def qa_check_tool(
    novel_id: str,
    chapter_id: str,
    chapter_number: int,
    target_word_count: int
) -> str:
    """
    执行 QA 质量检查。

    参数：
    - novel_id: 小说ID
    - chapter_id: 章节ID
    - chapter_number: 章节号
    - target_word_count: 目标字数

    返回：
    - QA Report：包含字数检查、一致性评分、问题列表等

    使用场景：
    - Reviewer 审核章节时检查质量
    - Editor 确认定稿前检查
    """
    import asyncio
    from app.services.chapter_workflow import PreflightService, QAGateService

    def _sync_qa_check():
        with SessionLocal() as db:
            try:
                # 获取章节内容
                chapter = chapter_service.get_chapter(db, chapter_id)
                if not chapter:
                    return "章节不存在"

                content = chapter.content or ""

                # 获取上下文
                preflight = PreflightService(db, novel_id)
                context = asyncio.run(preflight.execute(chapter_number, target_word_count))

                # 执行 QA 检查
                qa_service = QAGateService(db, novel_id)
                # 简化的 beat_sheet
                beat_sheet = [{"beat_id": "1", "target_words": target_word_count, "actual_words": len(content)}]

                report = asyncio.run(qa_service.check(
                    content, beat_sheet, target_word_count, context
                ))

                result = ["【QA 检查报告】"]
                result.append(f"实际字数: {report.get('actual_word_count', 0)}/{target_word_count}")

                if report.get("word_count_achieved"):
                    result.append("字数检查: ✅ 达标")
                else:
                    result.append(f"字数检查: ❌ 不足 (差 {target_word_count - report.get('actual_word_count', 0)} 字)")

                result.append(f"\n一致性评分: {report.get('consistency_score', 0):.1f}/5.0")
                result.append(f"伏笔处理: {'✅ 已处理' if report.get('foreshadow_handled') else '⚠️ 需关注'}")

                if report.get("issues"):
                    result.append("\n问题列表:")
                    for issue in report["issues"]:
                        result.append(f"  - {issue}")

                if report.get("suggestions"):
                    result.append("\n改进建议:")
                    for s in report["suggestions"]:
                        result.append(f"  - {s}")

                result.append(f"\n综合结果: {'✅ 通过' if report.get('passed') else '❌ 需修改'}")

                return "\n".join(result)
            except Exception as e:
                return f"QA 检查失败: {str(e)}"

    return await asyncio.to_thread(_sync_qa_check)


@tool
async def postmortem_tool(
    novel_id: str,
    chapter_id: str,
    chapter_number: int
) -> str:
    """
    执行 Postmortem 章节复盘。

    参数：
    - novel_id: 小说ID
    - chapter_id: 章节ID
    - chapter_number: 章节号

    返回：
    - Postmortem 结果：Canon 差异、伏笔更新、技巧沉淀、素材提取

    使用场景：
    - 章节完成后进行复盘
    - 自动更新记忆和知识库
    """
    import asyncio
    from app.services.chapter_workflow import PostmortemService

    def _sync_postmortem():
        with SessionLocal() as db:
            try:
                # 获取章节内容
                chapter = chapter_service.get_chapter(db, chapter_id)
                if not chapter:
                    return "章节不存在"

                content = chapter.content or ""

                # 执行 Postmortem
                service = PostmortemService(db, novel_id)
                result = asyncio.run(service.execute(
                    chapter_id=chapter_id,
                    chapter_number=chapter_number,
                    beat_sheet=[],
                    chapter_content=content,
                    qa_report={"consistency_score": 4.0}
                ))

                output = ["【Postmortem 复盘结果】"]
                output.append(f"章节: 第{chapter_number}章")

                # Canon 更新
                if result.get("canon_updates"):
                    output.append(f"\nCanon 更新: {len(result['canon_updates'])} 项")
                else:
                    output.append("\nCanon 更新: 无变更")

                # 伏笔更新
                foreshadow_updates = result.get("foreshadow_updates", [])
                if foreshadow_updates:
                    output.append(f"\n伏笔状态更新: {len(foreshadow_updates)} 项")
                    for u in foreshadow_updates[:3]:
                        output.append(f"  - {u.get('action')}: {u.get('thread_id')}")

                # 技巧沉淀
                techniques = result.get("techniques_mined", [])
                if techniques:
                    output.append(f"\n技巧沉淀: {len(techniques)} 条")

                # 素材提取
                materials = result.get("materials_mined", [])
                if materials:
                    output.append(f"\n素材提取: {len(materials)} 条")

                output.append(f"\n复盘记录ID: {result.get('postmortem_id')}")

                return "\n".join(output)
            except Exception as e:
                return f"Postmortem 执行失败: {str(e)}"

    return await asyncio.to_thread(_sync_postmortem)


@tool
async def get_expansion_suggestions_tool(
    novel_id: str,
    chapter_id: str,
    target_word_count: int
) -> str:
    """
    获取扩写建议。

    参数：
    - novel_id: 小说ID
    - chapter_id: 章节ID
    - target_word_count: 目标字数

    返回：
    - 扩写建议：按优先级提供具体的扩写方向

    使用场景：
    - Writer 发现字数不足时获取扩写方向
    - QA Gate 触发补写模式时
    """
    import asyncio
    from app.services.chapter_workflow import QAGateService

    def _sync_get_suggestions():
        with SessionLocal() as db:
            try:
                chapter = chapter_service.get_chapter(db, chapter_id)
                if not chapter:
                    return "章节不存在"

                content = chapter.content or ""

                qa_service = QAGateService(db, novel_id)
                suggestions = asyncio.run(qa_service.generate_expansion_suggestions(
                    content,
                    target_word_count,
                    [{"beat_id": "1", "target_words": target_word_count, "actual_words": len(content), "title": "主场景"}]
                ))

                if not suggestions:
                    return "字数已达标，无需扩写。"

                result = ["【扩写建议】"]
                result.append(f"当前字数: {len(content)}/{target_word_count}")
                result.append(f"差距: {target_word_count - len(content)} 字")
                result.append("")

                for s in suggestions:
                    result.append(f"### {s.get('beat_title', '主场景')}")
                    result.append(f"差距: {s.get('deficit', 0)} 字")
                    result.append("\n建议扩写方向（按优先级）:")
                    for sug in s.get("suggestions", []):
                        result.append(f"  {sug['priority']}. {sug['description']}")
                        result.append(f"     示例: {sug['example']}")
                    result.append("")

                return "\n".join(result)
            except Exception as e:
                return f"获取扩写建议失败: {str(e)}"

    return await asyncio.to_thread(_sync_get_suggestions)


# --- Word Count Constraint Tools ---

@tool
async def expand_content_tool(
    content: str,
    target_words: int,
    expansion_focus: str = "auto"
) -> str:
    """
    扩写内容以达到目标字数。

    参数：
    - content: 当前内容
    - target_words: 目标字数
    - expansion_focus: 扩写焦点，可选值: auto/conflict/cost/information/detail

    返回：
    - 扩写策略和建议

    使用场景：
    - Writer 写作后发现字数不足
    - QA Gate 触发自动补写模式
    """
    import asyncio
    from app.services.word_count import expand_content, WordCountService

    def _sync_expand():
        try:
            result = asyncio.run(expand_content(content, target_words))

            output = ["【扩写分析】"]
            output.append(f"当前字数: {result.get('current_words', 0)}")
            output.append(f"目标字数: {target_words}")
            output.append(f"差距: {result.get('deficit', 0)} 字")
            output.append("")

            strategies = result.get("strategies", [])
            if strategies:
                output.append("扩写策略（按优先级）:")
                for s in strategies:
                    output.append(f"\n### 优先级 {s['priority_order']}: {s['priority']}")
                    output.append(f"目标字数: {s['target_words']} 字")
                    output.append(f"策略: {s['description']}")
                    output.append("示例:")
                    for ex in s.get("examples", [])[:2]:
                        output.append(f"  - {ex}")

            return "\n".join(output)
        except Exception as e:
            return f"扩写分析失败: {str(e)}"

    return await asyncio.to_thread(_sync_expand)


@tool
async def condense_content_tool(
    content: str,
    target_words: int,
    preserve_points: str = ""
) -> str:
    """
    精简内容以达到目标字数。

    参数：
    - content: 当前内容
    - target_words: 目标字数
    - preserve_points: 需要保留的关键点（逗号分隔）

    返回：
    - 精简策略和建议

    使用场景：
    - 内容超出字数限制时精简
    - 优化章节长度
    """
    import asyncio
    from app.services.word_count import condense_content

    def _sync_condense():
        try:
            preserve_list = [p.strip() for p in preserve_points.split(",")] if preserve_points else []

            result = asyncio.run(condense_content(content, target_words, preserve_list))

            output = ["【精简分析】"]
            output.append(f"当前字数: {result.get('current_words', 0)}")
            output.append(f"目标字数: {target_words}")
            output.append(f"超出: {result.get('excess', 0)} 字")
            output.append("")

            strategies = result.get("strategies", [])
            if strategies:
                output.append("精简策略（按优先级）:")
                for s in strategies:
                    output.append(f"\n### 优先级 {s['priority']}: {s['action']}")
                    output.append(f"策略: {s['description']}")

            if preserve_list:
                output.append(f"\n保留关键点: {', '.join(preserve_list)}")

            return "\n".join(output)
        except Exception as e:
            return f"精简分析失败: {str(e)}"

    return await asyncio.to_thread(_sync_condense)


@tool
async def validate_word_count_tool(
    content: str,
    target_words: int
) -> str:
    """
    验证字数是否达标。

    ⚠️ 必须提供两个参数！
    - content: 要检查的文本内容（字符串）
    - target_words: 目标字数（整数，如3000）

    正确调用示例：
    validate_word_count_tool(content="完整的章节内容文本...", target_words=3000)

    错误调用示例：
    validate_word_count_tool()  # 缺少参数！

    参数：
    - content: 内容文本（必填）
    - target_words: 目标字数（必填，默认章节建议3000）

    返回：
    - 字数验证结果

    使用场景：
    - Writer 完成一段后自检
    - QA Gate 验证字数
    """
    import asyncio
    from app.services.word_count import WordCountValidator

    def _sync_validate():
        try:
            validator = WordCountValidator()
            result = validator.validate_chapter(content, target_words)

            output = ["【字数验证】"]
            output.append(f"实际字数: {result['actual_words']}")
            output.append(f"目标字数: {result['target_words']}")
            output.append(f"差距: {result['deficit']} 字")
            output.append(f"状态: {result['status']}")
            output.append(f"结果: {'✅ 通过' if result['valid'] else '❌ 不通过'}")

            return "\n".join(output)
        except Exception as e:
            return f"字数验证失败: {str(e)}"

    return await asyncio.to_thread(_sync_validate)


@tool
async def allocate_word_budget_tool(
    target_words: int,
    num_beats: int
) -> str:
    """
    分配字数预算到各场景。

    参数：
    - target_words: 总目标字数
    - num_beats: 场景数量

    返回：
    - 各场景的字数预算分配

    使用场景：
    - Planner 生成 Beat Sheet 时分配字数
    """
    from app.services.word_count import WordCountService

    def _sync_allocate():
        try:
            service = WordCountService()
            budgets = service.allocate_word_budget(target_words, num_beats)

            output = ["【字数预算分配】"]
            output.append(f"总目标字数: {target_words}")
            output.append(f"场景数量: {num_beats}")
            output.append("")

            total = 0
            for i, budget in enumerate(budgets):
                output.append(f"场景 {i+1}: {budget} 字")
                total += budget

            output.append(f"\n总计: {total} 字")

            return "\n".join(output)
        except Exception as e:
            return f"字数分配失败: {str(e)}"

    return await asyncio.to_thread(_sync_allocate)

# -----------------------------------------------------------------------------
# Tool Registry
# -----------------------------------------------------------------------------

# --- Agent-Specific Toolsets ---

# 1. Outline Agent (Plot Expert) - 使用三级大纲工具
OUTLINE_TOOLS = [
    list_novels_tool,
    create_novel_tool,
    delete_novel_tool,
    get_novel_info_tool,
    update_novel_info_tool,
    create_volume_tool,
    update_volume_tool,
    list_volumes_tool,
    delete_volume_tool,
    # 三级大纲工具在 OUTLINE_ADVANCED_TOOLS_IMPL 中定义
]

# 2. World Builder (Architect)
WORLD_TOOLS = [
    # 新的世界观工具
    list_world_categories_tool,
    get_world_setting_tool,
    create_world_category_tool,  # 创建自定义分类
    delete_world_category_tool,
    create_world_entry_tool,
    update_world_entry_tool,
    delete_world_entry_tool,
    search_world_entries_tool,
    # 旧的地图工具（保留）
    create_world_map_tool,
    update_world_map_tool,
    delete_world_map_tool,
    create_world_node_tool,
    update_world_node_tool,
    list_world_locations_tool,
    delete_world_node_tool,
    get_novel_info_tool, # Context
]

# 3. Character Agent (Character Designer)
CHARACTER_TOOLS = [
    create_character_tool,
    update_character_tool,
    list_characters_tool,
    delete_character_tool,
    list_character_relationships_tool,
    create_character_relationship_tool,
    update_character_relationship_tool,
    delete_character_relationship_tool,
    get_novel_info_tool, # Context
    generate_character_avatar_tool,
]

# 4. Chapter Planner (Chapter Planner)
PLANNER_TOOLS = [
    list_volumes_tool,
    list_chapters_tool,
    delete_chapter_tool,
    get_novel_info_tool,
    get_chapter_content_tool, # Check existing content
    # Foreshadow Tools - 强制接入
    create_plot_thread_tool,
    update_plot_thread_status_tool,
    list_plot_threads_tool,
    get_plot_thread_context_tool,
    # Five-Stage Workflow Tools
    preflight_tool,
    generate_beat_sheet_tool,
    # Word Count Tools
    allocate_word_budget_tool,
    # 爽点、技巧、素材等工具通过 _IMPL 列表添加
]

# 5. Writer Agent (Writer)
WRITER_TOOLS = [
    create_chapter_tool,
    update_chapter_content_tool,
    get_chapter_content_tool,
    list_chapters_tool,
    get_novel_info_tool,
    list_characters_tool, # Context
    list_world_locations_tool, # Context (旧)
    get_world_setting_tool, # Context (新)
    # Five-Stage Workflow Tools
    preflight_tool,
    get_expansion_suggestions_tool,
    # Foreshadow Tools
    create_plot_thread_tool,
    update_plot_thread_status_tool,
    # Word Count Tools
    validate_word_count_tool,
    expand_content_tool,
    condense_content_tool,
    # 其他工具（技巧、素材、风格、爽点、研究者）通过 _IMPL 列表添加
]

# 6. Reviewer Agent (Reviewer) - Read Only
REVIEWER_TOOLS = [
    list_novels_tool,
    get_novel_info_tool,
    list_volumes_tool,
    list_chapters_tool,
    get_chapter_content_tool,
    list_characters_tool,
    list_world_locations_tool,
    get_world_setting_tool, # 新增：查看世界观设定
    # Foreshadow Tools - 强制接入
    list_plot_threads_tool,
    get_foreshadow_checklist_tool,
    update_plot_thread_status_tool,
    get_plot_thread_report_tool,
    # Five-Stage Workflow Tools
    qa_check_tool,
    postmortem_tool,
]

# 7. Editor Agent (Polisher)
EDITOR_TOOLS = [
    update_chapter_content_tool,
    get_chapter_content_tool,
    qa_check_tool,
    validate_word_count_tool,
    expand_content_tool,
    condense_content_tool,
    # 伏笔工具
    update_plot_thread_status_tool,
    # 其他工具（风格、技巧、素材）通过 _IMPL 列表添加
]

# Legacy/General groupings
PLOT_TOOLS = OUTLINE_TOOLS 
STORY_TOOLS = WRITER_TOOLS
# CHARACTER_TOOLS is already defined above

# Additional Tools for General Assistant
STYLE_TOOLS_IMPL = [
    list_author_styles_tool,
    get_author_style_details_tool,
    create_author_style_tool,
    delete_author_style_tool,
]

STATISTICS_TOOLS_IMPL = [
    get_novel_statistics_tool,
]

INSPIRATION_TOOLS_IMPL = [
    create_inspiration_tool,
    list_inspirations_tool,
    delete_inspiration_tool,
]

# --- Technique Library Tools (技巧库工具) ---

@tool
async def recommend_techniques_tool(novel_id: str, scenario: str, top_k: int = 5) -> str:
    """
    根据场景推荐写作技巧。

    参数：
    - novel_id: 小说ID
    - scenario: 当前场景描述（如"打斗场景"、"情感对话"、"悬念埋设"）
    - top_k: 返回数量，默认5条

    使用场景：
    - Planner规划章节时获取技巧建议
    - Writer写作前查看相关技巧
    - 用户询问"如何写好打斗场景"
    """
    from app.services.technique_library import TechniqueLibraryService
    from app.models.novel import Novel

    with SessionLocal() as db:
        try:
            novel = db.query(Novel).filter(Novel.id == novel_id).first()
            if not novel:
                return "小说不存在"

            service = TechniqueLibraryService(db, novel_id)
            techniques = await service.match_techniques_for_scene(scene_description=scenario, top_k=top_k)

            if not techniques:
                return f"未找到与'{scenario}'相关的技巧建议。"

            result = [f"--- 推荐技巧 ({scenario}) ---\n"]
            for i, tech in enumerate(techniques, 1):
                result.append(f"{i}. {tech.get('title', '未命名技巧')}")
                result.append(f"   分类: {tech.get('category', '未分类')}")
                result.append(f"   适用场景: {tech.get('applicable_scenarios', '通用')}")
                if tech.get('steps'):
                    result.append(f"   步骤: {' → '.join(tech['steps'][:3])}")
                result.append("")

            return "\n".join(result)
        except Exception as e:
            return f"推荐技巧失败: {str(e)}"


@tool
async def create_technique_tool(
    novel_id: str,
    title: str,
    content: str,
    category: str = None,
    applicable_scenarios: str = None,
    steps: str = None,
    example: str = None
) -> str:
    """
    创建新的写作技巧条目。

    参数：
    - novel_id: 小说ID
    - title: 技巧名称
    - content: 技巧内容描述
    - category: 技巧分类（叙事/对话/描写/节奏控制/视角/悬念/情感/人物/结构）
    - applicable_scenarios: 适用场景
    - steps: 操作步骤，用分号分隔
    - example: 示例

    使用场景：
    - 从优秀作品中提炼技巧
    - Postmortem复盘时沉淀有效写法
    """
    from app.services.technique_library import TechniqueLibraryService
    from app.models.novel import Novel

    with SessionLocal() as db:
        try:
            novel = db.query(Novel).filter(Novel.id == novel_id).first()
            if not novel:
                return "小说不存在"

            service = TechniqueLibraryService(db, novel_id)

            steps_list = [s.strip() for s in steps.split(';')] if steps else None

            technique = await service.create_technique(
                title=title,
                content=content,
                user_id=novel.user_id,
                category=category,
                applicable_scenarios=applicable_scenarios,
                steps=steps_list,
                example=example
            )

            return f"成功创建技巧: {technique.title} (ID: {technique.id})"
        except Exception as e:
            return f"创建技巧失败: {str(e)}"


# --- Material Library Tools (素材库工具) ---

@tool
async def recommend_materials_tool(novel_id: str, scene_description: str, category: str = None, top_k: int = 5) -> str:
    """
    根据场景描述推荐素材。

    参数：
    - novel_id: 小说ID
    - scene_description: 当前场景描述
    - category: 素材分类（描写/对话/情感/比喻/爽点/金句/设定/情节模板），可选
    - top_k: 返回数量，默认5条

    使用场景：
    - Writer写作时获取素材灵感
    - 用户询问"有没有描写夜晚的素材"
    """
    from app.services.material_library import MaterialLibraryService
    from app.models.novel import Novel

    with SessionLocal() as db:
        try:
            novel = db.query(Novel).filter(Novel.id == novel_id).first()
            if not novel:
                return "小说不存在"

            service = MaterialLibraryService(db, novel_id)
            materials = await service.search_materials_for_scene(
                scene_description=scene_description,
                category=category,
                top_k=top_k
            )

            if not materials:
                return f"未找到与'{scene_description}'相关的素材。"

            result = [f"--- 推荐素材 ({scene_description}) ---\n"]
            for i, mat in enumerate(materials, 1):
                content = mat.get('content', '')
                result.append(f"{i}. {content[:150]}{'...' if len(content) > 150 else ''}")
                result.append(f"   分类: {mat.get('category', '未分类')}")
                result.append(f"   质量: {mat.get('quality_score', 5)}/10")
                result.append("")

            return "\n".join(result)
        except Exception as e:
            return f"推荐素材失败: {str(e)}"


@tool
async def create_material_tool(
    novel_id: str,
    content: str,
    title: str = None,
    category: str = None,
    source: str = None
) -> str:
    """
    创建新的写作素材条目。

    参数：
    - novel_id: 小说ID
    - content: 素材内容
    - title: 素材标题，可选
    - category: 素材分类（描写/对话/情感/比喻/爽点/金句/设定/情节模板）
    - source: 来源说明

    使用场景：
    - 收集优秀段落作为素材
    - Postmortem时沉淀金句意象
    """
    from app.services.material_library import MaterialLibraryService
    from app.models.novel import Novel

    with SessionLocal() as db:
        try:
            novel = db.query(Novel).filter(Novel.id == novel_id).first()
            if not novel:
                return "小说不存在"

            service = MaterialLibraryService(db, novel_id)

            material = await service.create_material(
                content=content,
                user_id=novel.user_id,
                title=title,
                category=category,
                source=source
            )

            return f"成功创建素材: {material.title} (ID: {material.id})"
        except Exception as e:
            return f"创建素材失败: {str(e)}"


# --- Researcher Tools (研究者搜索工具) ---

async def _tvly_search_impl(query: str, max_results: int = 5, search_depth: str = "basic") -> str:
    from app.services.researcher_service import ResearcherService

    cleaned_query = str(query or "").strip()
    if not cleaned_query:
        return "搜索失败: query 不能为空。"

    limited_results = max(1, min(int(max_results or 5), 10))
    normalized_depth = str(search_depth or "basic").strip().lower()
    if normalized_depth not in {"basic", "advanced"}:
        normalized_depth = "basic"

    service = ResearcherService()
    try:
        results = await service.search(
            cleaned_query,
            max_results=limited_results,
            search_depth=normalized_depth,
        )
        if not results:
            return f"搜索'{cleaned_query}'未找到相关结果。"

        result_lines = [
            f"--- Tvly 搜索结果: {cleaned_query} ---",
            f"搜索深度: {normalized_depth} | 返回数量: {min(len(results), limited_results)}",
            "",
        ]
        for i, item in enumerate(results[:limited_results], 1):
            result_lines.append(f"{i}. {item.title}")
            result_lines.append(f"   内容: {item.content[:220]}{'...' if len(item.content) > 220 else ''}")
            result_lines.append(f"   来源: {item.url}")
            result_lines.append(f"   相关度: {item.score:.3f}")
            result_lines.append("")
        return "\n".join(result_lines)
    except Exception as e:
        return f"搜索失败: {str(e)}"
    finally:
        await service.close()


@tool
async def tvly_web_search_tool(query: str, max_results: int = 5, search_depth: str = "basic") -> str:
    """
    使用 Tvly(Tavily) 进行联网搜索，返回可用于小说创作的外部灵感信息。

    参数：
    - query: 搜索关键词或问题
    - max_results: 返回结果数（1-10）
    - search_depth: 搜索深度（basic/advanced）
    """
    return await _tvly_search_impl(query=query, max_results=max_results, search_depth=search_depth)


@tool
async def web_search_tool(query: str, search_type: str = "general") -> str:
    """
    联网搜索相关信息（兼容旧工具名）。

    参数：
    - query: 搜索关键词或问题
    - search_type: 搜索类型（general/technique/material）

    使用场景：
    - 智能体发现知识盲区时主动搜索
    - 用户请求搜索特定内容
    - 需要参考其他小说的写法
    """
    normalized_type = str(search_type or "general").strip().lower()
    depth = "advanced" if normalized_type in {"technique", "material"} else "basic"
    max_results = 6 if normalized_type == "material" else 5
    return await _tvly_search_impl(query=query, max_results=max_results, search_depth=depth)


@tool
def detect_knowledge_gap_tool(context: str, content_type: str = "chapter") -> str:
    """
    检测内容中的知识盲区。

    参数：
    - context: 需要检测的文本内容
    - content_type: 内容类型（chapter/outline/character）

    使用场景：
    - Writer写作前检测是否需要搜索
    - Reviewer审核时发现知识盲区
    """
    from app.services.researcher_service import ResearcherService

    try:
        service = ResearcherService()
        gaps = service.detect_knowledge_gaps(context)

        if not gaps:
            return "未检测到明显的知识盲区。"

        result_lines = ["--- 检测到的知识盲区 ---\n"]
        for gap in gaps:
            result_lines.append(f"- [{gap.gap_type}] {gap.description}")
            result_lines.append(f"  建议搜索: {', '.join(gap.keywords)}")
            result_lines.append("")

        return "\n".join(result_lines)
    except Exception as e:
        return f"检测失败: {str(e)}"


# --- Cool Point Tools (爽点规划工具) ---

@tool
def get_cool_point_suggestions_tool(novel_id: str, chapter_number: int = None, scene_type: str = None) -> str:
    """
    获取爽点规划建议。

    参数：
    - novel_id: 小说ID
    - chapter_number: 章节号，可选
    - scene_type: 场景类型（打脸/逆袭/升级/反转/装逼），可选

    使用场景：
    - Planner规划章节时获取爽点建议
    - Writer写作时参考爽点写法
    """
    from app.services.cool_point_service import CoolPointService

    with SessionLocal() as db:
        try:
            service = CoolPointService(db, novel_id)

            if chapter_number:
                suggestions = service.get_chapter_cool_point_suggestions(chapter_number)
            else:
                suggestions = service.get_novel_cool_point_suggestions()

            if not suggestions:
                return "暂无爽点建议。"

            result_lines = ["--- 爽点建议 ---\n"]
            for sug in suggestions[:5]:
                result_lines.append(f"- 类型: {sug.get('type', '未知')}")
                result_lines.append(f"  描述: {sug.get('description', '')}")
                result_lines.append(f"  强度建议: {sug.get('intensity', '中等')}")
                result_lines.append("")

            return "\n".join(result_lines)
        except Exception as e:
            return f"获取爽点建议失败: {str(e)}"


@tool
def create_cool_point_tool(
    novel_id: str,
    point_type: str,
    description: str,
    chapter_number: int = None,
    intensity: int = 5,
    emotion_curve: str = None
) -> str:
    """
    创建/记录爽点。

    参数：
    - novel_id: 小说ID
    - point_type: 爽点类型（打脸/逆袭/升级/反转/装逼/收获/复仇/碾压）
    - description: 爽点描述
    - chapter_number: 所在章节号
    - intensity: 爽点强度（1-10）
    - emotion_curve: 情绪曲线（压抬爆收/平爆收/压爆）

    使用场景：
    - Writer写作时记录爽点
    - Planner规划时预设爽点
    """
    from app.services.cool_point_service import CoolPointService

    with SessionLocal() as db:
        try:
            service = CoolPointService(db, novel_id)

            cool_point = service.create_cool_point(
                point_type=point_type,
                description=description,
                chapter_number=chapter_number,
                intensity=intensity,
                emotion_curve=emotion_curve
            )

            return f"成功记录爽点: {point_type} - {description[:50]}... (强度: {intensity}/10)"
        except Exception as e:
            return f"记录爽点失败: {str(e)}"


# --- Style Application Tools (风格应用工具) ---

@tool
def apply_style_to_content_tool(novel_id: str, content: str, style_id: str = None, intensity: float = 0.6, task_id: str = None) -> str:
    """
    将写作风格应用到内容中。

    参数：
    - novel_id: 小说ID
    - content: 需要风格化的内容
    - style_id: 风格ID，可选（不提供则使用小说默认风格）
    - intensity: 风格强度（0.1-1.0），默认0.6
    - task_id: 任务ID（可选，用于创作链路日志）

    使用场景：
    - Editor润色时应用风格
    - Writer写作后调整风格
    """
    from app.services.style_coach import StyleCoachService
    from app.models.author_style import AuthorStyle
    from app.services.creation_chain_logger import log_style_application

    with SessionLocal() as db:
        try:
            if style_id:
                style = db.query(AuthorStyle).filter(AuthorStyle.id == style_id).first()
                if not style:
                    return "风格不存在"
            else:
                # 获取小说默认风格
                style = db.query(AuthorStyle).filter(
                    AuthorStyle.novel_id == novel_id,
                    AuthorStyle.is_active == True
                ).first()

            if not style:
                return "未找到可用风格，请先创建或指定风格"

            service = StyleCoachService(db)
            styled_content = service.apply_style(
                content=content,
                style_profile=style.style_profile,
                intensity=intensity
            )

            # 记录风格应用日志
            log_style_application(
                novel_id=novel_id,
                style_name=style.name,
                style_intensity=intensity,
                task_id=task_id
            )

            return f"风格化结果:\n{styled_content}"
        except Exception as e:
            return f"风格化失败: {str(e)}"


@tool
def analyze_writing_style_tool(novel_id: str, sample_text: str, style_name: str = None) -> str:
    """
    分析文本的写作风格并创建风格档案。

    参数：
    - novel_id: 小说ID
    - sample_text: 样本文本（建议至少500字）
    - style_name: 风格名称，可选

    使用场景：
    - 用户上传喜欢的作品样本
    - 从优秀作品中提取风格
    """
    from app.services.style_coach import StyleCoachService
    from app.models.novel import Novel

    with SessionLocal() as db:
        try:
            novel = db.query(Novel).filter(Novel.id == novel_id).first()
            if not novel:
                return "小说不存在"

            service = StyleCoachService(db)
            style_profile = service.analyze_style(sample_text)

            # 创建风格记录
            style = service.create_style_from_analysis(
                novel_id=novel_id,
                name=style_name or "自定义风格",
                style_profile=style_profile
            )

            result = [
                f"成功创建风格档案: {style.name}",
                f"风格ID: {style.id}",
                "",
                "--- 风格特征 ---",
                f"叙述风格: {style_profile.get('narration', {}).get('summary', '未分析')}",
                f"语言特点: {style_profile.get('language', {}).get('summary', '未分析')}",
                f"节奏特征: {style_profile.get('rhythm', {}).get('summary', '未分析')}",
            ]

            return "\n".join(result)
        except Exception as e:
            return f"分析风格失败: {str(e)}"


@tool
def select_preset_style_tool(novel_id: str, preset_name: str, intensity: float = 0.6) -> str:
    """
    为小说选择预设写作风格。

    参数：
    - novel_id: 小说ID
    - preset_name: 预设风格名称，可选值：
      - "金庸": 金庸风格（传统武侠）
      - "古龙": 古龙风格（简洁写意）
      - "猫腻": 猫腻风格（细腻现代）
      - "逆天邪神": 逆天邪神风格（玄幻爽文，快节奏装逼打脸）
    - intensity: 风格强度 0.0-1.0（默认0.6）

    使用场景：
    - 开始创作前选择写作风格
    - 玄幻爽文推荐使用"逆天邪神"风格
    - 传统武侠推荐使用"金庸"或"古龙"风格
    """
    import asyncio
    from app.services.style_coach import StyleCoachService
    from app.models.author_style import PresetStyle
    from app.models.novel import Novel

    with SessionLocal() as db:
        try:
            # 验证预设名称
            if preset_name not in PresetStyle.all():
                available = ", ".join(PresetStyle.all())
                return f"无效的预设风格: {preset_name}。可用风格: {available}"

            novel = db.query(Novel).filter(Novel.id == novel_id).first()
            if not novel:
                return "小说不存在"

            user_id = novel.user_id
            service = StyleCoachService(db, novel_id)

            # 创建预设风格
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                style = loop.run_until_complete(
                    service.create_preset_style(
                        preset_name=preset_name,
                        user_id=user_id,
                        novel_id=novel_id,
                        intensity=intensity
                    )
                )
            finally:
                loop.close()

            # 获取风格特征摘要
            profile = PresetStyle.get_default_profile(preset_name)

            result = [
                f"✓ 成功为小说选择写作风格: {preset_name}",
                f"风格ID: {style.id}",
                f"风格强度: {intensity}",
                "",
                "--- 风格特征 ---",
            ]

            if profile.get("markers_profile", {}).get("catchphrases"):
                result.append(f"常用词: {', '.join(profile['markers_profile']['catchphrases'][:5])}")

            if profile.get("writing_guidelines"):
                result.append("")
                result.append("写作指导:")
                for guideline in profile["writing_guidelines"][:5]:
                    result.append(f"  {guideline}")

            result.append("")
            result.append("此风格将应用于后续章节创作。")

            return "\n".join(result)
        except Exception as e:
            return f"选择风格失败: {str(e)}"


@tool
def list_available_styles_tool() -> str:
    """
    列出所有可用的预设写作风格。

    返回每个风格的简介和适用场景。
    """
    from app.models.author_style import PresetStyle

    styles_info = [
        ("金庸", "传统武侠风格", "古风武侠、江湖题材", "叙事沉稳、人物立体、情节完整"),
        ("古龙", "简洁写意风格", "武侠、悬疑", "短句为主、留白艺术、氛围营造"),
        ("猫腻", "细腻现代风格", "玄幻、都市", "心理细腻、文笔优美、节奏适中"),
        ("逆天邪神", "玄幻爽文风格", "玄幻、修真、爽文", "快节奏、装逼打脸、一招制敌"),
    ]

    lines = ["=== 可用写作风格 ===", ""]

    for name, desc, genre, features in styles_info:
        lines.append(f"【{name}】")
        lines.append(f"  风格: {desc}")
        lines.append(f"  适用: {genre}")
        lines.append(f"  特点: {features}")
        lines.append("")

    lines.append("使用 select_preset_style_tool 为小说选择风格")
    lines.append("示例: select_preset_style_tool(novel_id='xxx', preset_name='逆天邪神')")

    return "\n".join(lines)


# --- Outline Tools (三级大纲工具) ---

@tool
def create_master_outline_tool(
    novel_id: str,
    core_synopsis: str,
    protagonist_arc: str = None,
    ending_direction: str = None,
    volume_count: int = None,
    total_word_count: int = None,
    main_conflicts: str = None,
    key_milestones: str = None
) -> str:
    """
    创建小说总大纲（L1级大纲）。

    参数：
    - novel_id: 小说ID
    - core_synopsis: 核心梗概（一段话概括故事核心）
    - protagonist_arc: 主角弧线（JSON格式，包含start_state, midpoint_change, end_state, growth_points）
    - ending_direction: 结局方向
    - volume_count: 建议卷数（根据总字数自动计算，约10万字一卷）
    - total_word_count: 预计总字数
    - main_conflicts: 主要冲突线（JSON数组格式）
    - key_milestones: 关键节点（JSON数组格式）

    字数与卷数换算：
    - 10万字以内：1卷
    - 10-30万字：2卷
    - 30-60万字：3卷
    - 60万字以上：每增加20万字增加1卷

    使用场景：
    - Outline Agent创建小说总大纲
    - 为后续分卷大纲提供指导框架
    """
    from app.services.outline_service import OutlineService
    import asyncio
    import json

    with SessionLocal() as db:
        try:
            service = OutlineService(db, novel_id)

            # 解析JSON字段
            protagonist_arc_dict = None
            if protagonist_arc:
                try:
                    protagonist_arc_dict = json.loads(protagonist_arc) if isinstance(protagonist_arc, str) else protagonist_arc
                except:
                    protagonist_arc_dict = {"arc": protagonist_arc}

            main_conflicts_list = None
            if main_conflicts:
                try:
                    main_conflicts_list = json.loads(main_conflicts) if isinstance(main_conflicts, str) else main_conflicts
                except:
                    main_conflicts_list = [{"conflict": main_conflicts}]

            key_milestones_list = None
            if key_milestones:
                try:
                    key_milestones_list = json.loads(key_milestones) if isinstance(key_milestones, str) else key_milestones
                except:
                    key_milestones_list = [{"milestone": key_milestones}]

            # 如果没有提供卷数但有总字数，自动计算
            if volume_count is None and total_word_count:
                if total_word_count <= 100000:
                    volume_count = 1
                elif total_word_count <= 300000:
                    volume_count = 2
                elif total_word_count <= 600000:
                    volume_count = 3
                else:
                    volume_count = 3 + (total_word_count - 600000) // 200000

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                master_outline = loop.run_until_complete(
                    service.create_master_outline(
                        core_synopsis=core_synopsis,
                        protagonist_arc=protagonist_arc_dict,
                        ending_direction=ending_direction,
                        volume_count=volume_count or 1,
                        total_word_count=total_word_count or 100000,
                        main_conflicts=main_conflicts_list,
                        key_milestones=key_milestones_list
                    )
                )
            finally:
                loop.close()

            return f"成功创建总大纲: 《{core_synopsis[:30]}...》\n卷数: {volume_count or 1}\n总字数: {total_word_count or 100000}\nID: {master_outline.id}"
        except Exception as e:
            return f"创建总大纲失败: {str(e)}"


@tool
def calculate_outline_structure_tool(
    novel_id: str,
    total_word_count: int,
    genre: str = None
) -> str:
    """
    根据总字数智能计算大纲结构。

    参数：
    - novel_id: 小说ID
    - total_word_count: 预计总字数
    - genre: 小说类型（可选，用于调整节奏建议）

    返回：
    - volume_count: 建议卷数
    - chapters_per_volume: 每卷章节数
    - words_per_chapter: 每章字数（默认2500字）
    - suggested_pacing: 建议节奏模式
    """
    import json

    WORDS_PER_CHAPTER = 2500
    WORDS_PER_VOLUME = 30000

    total_chapters = total_word_count // WORDS_PER_CHAPTER

    if total_word_count <= 100000:
        volumes = 1
        pacing = "紧凑单卷结构，适合短篇爽文"
    elif total_word_count <= 300000:
        volumes = 2
        pacing = "双卷结构，第一卷铺垫+第二卷高潮"
    elif total_word_count <= 600000:
        volumes = 3
        pacing = "三幕式结构，起承转合完整"
    else:
        volumes = 3 + (total_word_count - 600000) // 200000
        pacing = "多卷长篇结构，建议每卷独立主题"

    chapters_per_volume = total_chapters // volumes if volumes > 0 else total_chapters

    # 根据类型调整建议
    genre_tips = ""
    if genre:
        if "爽文" in genre or "玄幻" in genre:
            genre_tips = "\n类型建议: 爽文类型建议每章都有情绪起伏，高潮章节字数可适当增加"
        elif "言情" in genre:
            genre_tips = "\n类型建议: 言情类型注重情感铺垫，可适当增加章节用于感情线发展"
        elif "悬疑" in genre:
            genre_tips = "\n类型建议: 悬疑类型建议每卷设置一个谜团，在下一卷揭晓"

    result = {
        "volume_count": volumes,
        "total_chapters": total_chapters,
        "chapters_per_volume": chapters_per_volume,
        "words_per_chapter": WORDS_PER_CHAPTER,
        "suggested_pacing": pacing + genre_tips
    }

    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def create_volume_outline_tool(
    novel_id: str,
    volume_number: int,
    title: str,
    theme: str = None,
    volume_climax: str = None,
    word_budget: int = 30000
) -> str:
    """
    创建分卷大纲。

    参数：
    - novel_id: 小说ID
    - volume_number: 卷号
    - title: 卷标题
    - theme: 卷主题
    - volume_climax: 卷末高潮描述
    - word_budget: 字数预算

    使用场景：
    - Outline Agent创建分卷大纲
    - 完善小说结构规划
    """
    from app.services.outline_service import OutlineService
    import asyncio

    with SessionLocal() as db:
        try:
            service = OutlineService(db, novel_id)

            # 使用同步方式调用异步方法
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                volume_outline = loop.run_until_complete(
                    service.create_volume_outline(
                        volume_number=volume_number,
                        title=title,
                        theme=theme,
                        volume_climax=volume_climax,
                        word_budget=word_budget
                    )
                )
            finally:
                loop.close()

            return f"成功创建分卷大纲: 第{volume_number}卷《{title}》(ID: {volume_outline.id})"
        except Exception as e:
            return f"创建分卷大纲失败: {str(e)}"


@tool
def generate_volume_outline_incremental_tool(
    novel_id: str,
    volume_number: int,
    start_chapter: int = None,
    end_chapter: int = None,
    title: str = None,
    theme: str = None,
    chapter_plans: str = None,
    volume_climax: str = None
) -> str:
    """
    增量生成分卷大纲。

    参数：
    - novel_id: 小说ID
    - volume_number: 卷号
    - start_chapter: 起始章节（默认接续上一卷）
    - end_chapter: 结束章节（默认本卷全部）
    - title: 卷标题
    - theme: 卷主题
    - chapter_plans: 章节规划（JSON数组格式）
    - volume_climax: 卷末高潮描述

    支持分多次调用，每次生成部分章节规划。

    使用场景：
    - 大型小说分批生成分卷大纲
    - 在已有大纲基础上增量添加
    """
    from app.services.outline_service import OutlineService
    import asyncio
    import json

    with SessionLocal() as db:
        try:
            service = OutlineService(db, novel_id)

            # 获取已有大纲上下文
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                context = loop.run_until_complete(service.get_outline_context())
            finally:
                loop.close()

            # 检查是否已有该卷大纲
            existing = None
            for vo in context.get("volume_data", []):
                if vo.volume_number == volume_number:
                    existing = vo
                    break

            # 解析章节规划
            chapter_plans_list = None
            if chapter_plans:
                try:
                    chapter_plans_list = json.loads(chapter_plans) if isinstance(chapter_plans, str) else chapter_plans
                except:
                    chapter_plans_list = None

            # 如果已有该卷大纲，更新；否则创建
            if existing:
                # 更新现有大纲
                if chapter_plans_list:
                    existing.chapter_plans = chapter_plans_list
                if theme:
                    existing.theme = theme
                if volume_climax:
                    existing.volume_climax = volume_climax
                db.commit()
                return f"已更新第{volume_number}卷大纲，包含 {len(chapter_plans_list or [])} 个章节规划"
            else:
                # 创建新大纲
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    # 计算起始章节
                    if start_chapter is None:
                        # 根据已有卷计算起始章节
                        existing_chapters = 0
                        for vo in context.get("volume_data", []):
                            if vo.volume_number < volume_number and vo.chapter_plans:
                                existing_chapters += len(vo.chapter_plans)
                        start_chapter = existing_chapters + 1

                    volume_outline = loop.run_until_complete(
                        service.create_volume_outline(
                            volume_number=volume_number,
                            title=title or f"第{volume_number}卷",
                            theme=theme,
                            chapter_plans=chapter_plans_list,
                            volume_climax=volume_climax
                        )
                    )
                finally:
                    loop.close()

                return f"成功创建第{volume_number}卷大纲《{title or f'第{volume_number}卷'}》\n起始章节: {start_chapter}\nID: {volume_outline.id}"
        except Exception as e:
            return f"增量生成分卷大纲失败: {str(e)}"


@tool
def get_master_outline_tool(novel_id: str) -> str:
    """
    获取小说的总大纲（L1级大纲）。

    参数：
    - novel_id: 小说ID

    返回：
    - 总大纲的详细信息，包括核心梗概、主角弧线、结局方向等

    使用场景：
    - 查看已有大纲内容
    - 在创建分卷大纲前了解总体框架
    - 确保内容连贯性
    """
    from app.services.outline_service import OutlineService
    import asyncio
    import json

    with SessionLocal() as db:
        try:
            service = OutlineService(db, novel_id)

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                master = loop.run_until_complete(service.get_master_outline())
            finally:
                loop.close()

            if not master:
                return "该小说尚未创建总大纲。请使用 create_master_outline_tool 创建。"

            result = [
                "=== 总大纲 ===",
                f"ID: {master.id}",
                f"核心梗概: {master.core_synopsis}",
                f"结局方向: {master.ending_direction or '未设定'}",
                f"卷数: {master.volume_count}",
                f"总字数: {master.total_word_count}",
            ]

            if master.protagonist_arc:
                result.append(f"主角弧线: {json.dumps(master.protagonist_arc, ensure_ascii=False)}")

            if master.main_conflicts:
                result.append(f"主要冲突: {json.dumps(master.main_conflicts, ensure_ascii=False, indent=2)}")

            if master.key_milestones:
                result.append(f"关键节点: {json.dumps(master.key_milestones, ensure_ascii=False, indent=2)}")

            return "\n".join(result)
        except Exception as e:
            return f"获取总大纲失败: {str(e)}"


@tool
def list_volume_outlines_tool(novel_id: str) -> str:
    """
    列出小说的所有分卷大纲。

    参数：
    - novel_id: 小说ID

    返回：
    - 所有分卷大纲的摘要信息

    使用场景：
    - 查看已创建的分卷结构
    - 了解小说整体架构
    """
    from app.services.outline_service import OutlineService
    import asyncio
    import json

    with SessionLocal() as db:
        try:
            service = OutlineService(db, novel_id)

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                volumes = loop.run_until_complete(service.get_volume_outlines())
            finally:
                loop.close()

            if not volumes:
                return "该小说尚未创建分卷大纲。请使用 create_volume_outline_tool 或 generate_volume_outline_incremental_tool 创建。"

            result = ["=== 分卷大纲列表 ===", ""]
            for vo in volumes:
                chapter_count = len(vo.chapter_plans) if vo.chapter_plans else 0
                result.append(f"第{vo.volume_number}卷: 《{vo.title or '未命名'}》")
                result.append(f"  主题: {vo.theme or '未设定'}")
                result.append(f"  章节数: {chapter_count}")
                result.append(f"  字数预算: {vo.word_budget}")
                result.append(f"  高潮: {vo.volume_climax or '未设定'}")
                result.append(f"  ID: {vo.id}")
                result.append("")

            return "\n".join(result)
        except Exception as e:
            return f"获取分卷大纲失败: {str(e)}"


@tool
def update_master_outline_tool(novel_id: str, patch_json: str) -> str:
    """
    更新总大纲（L1）。

    参数：
    - novel_id: 小说ID
    - patch_json: 需要更新的字段 JSON（例如 {"core_synopsis":"...", "volume_count":4}）
    """
    from app.services.outline_service import OutlineService
    import asyncio
    import json

    with SessionLocal() as db:
        try:
            payload = json.loads(patch_json) if isinstance(patch_json, str) else patch_json
            if not isinstance(payload, dict):
                return "更新总大纲失败: patch_json 必须是 JSON 对象"

            service = OutlineService(db, novel_id)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                updated = loop.run_until_complete(service.update_master_outline(**payload))
            finally:
                loop.close()

            if not updated:
                return "更新总大纲失败: 未找到总大纲"
            return f"成功更新总大纲(ID: {updated.id})"
        except Exception as e:
            return f"更新总大纲失败: {str(e)}"


@tool
def delete_master_outline_tool(novel_id: str) -> str:
    """
    删除总大纲（L1）。

    参数：
    - novel_id: 小说ID
    """
    from app.services.outline_service import OutlineService
    import asyncio

    with SessionLocal() as db:
        try:
            service = OutlineService(db, novel_id)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(service.delete_master_outline())
            finally:
                loop.close()

            if not isinstance(result, dict) or not result.get("deleted"):
                return "删除总大纲失败: 未找到总大纲"
            return (
                "成功删除总大纲，"
                f"并级联删除分卷大纲 {int(result.get('deleted_volume_count', 0))} 条、"
                f"章节细纲 {int(result.get('deleted_chapter_count', 0))} 条"
            )
        except Exception as e:
            return f"删除总大纲失败: {str(e)}"


@tool
def update_volume_outline_tool(novel_id: str, volume_number: int, patch_json: str) -> str:
    """
    更新分卷大纲（L2）。

    参数：
    - novel_id: 小说ID
    - volume_number: 卷号
    - patch_json: 需要更新的字段 JSON（例如 {"title":"新卷名","theme":"..."})
    """
    from app.services.outline_service import OutlineService
    import asyncio
    import json

    with SessionLocal() as db:
        try:
            payload = json.loads(patch_json) if isinstance(patch_json, str) else patch_json
            if not isinstance(payload, dict):
                return "更新分卷大纲失败: patch_json 必须是 JSON 对象"

            service = OutlineService(db, novel_id)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                updated = loop.run_until_complete(service.update_volume_outline(volume_number, **payload))
            finally:
                loop.close()

            if not updated:
                return f"更新分卷大纲失败: 未找到第{volume_number}卷"
            return f"成功更新第{volume_number}卷大纲(ID: {updated.id})"
        except Exception as e:
            return f"更新分卷大纲失败: {str(e)}"


@tool
def delete_volume_outline_tool(novel_id: str, volume_number: int) -> str:
    """
    删除分卷大纲（L2）。

    参数：
    - novel_id: 小说ID
    - volume_number: 卷号
    """
    from app.services.outline_service import OutlineService
    import asyncio

    with SessionLocal() as db:
        try:
            service = OutlineService(db, novel_id)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(service.delete_volume_outline(volume_number))
            finally:
                loop.close()

            if not result.get("deleted"):
                return f"删除分卷大纲失败: 未找到第{volume_number}卷"
            deleted_chapter_count = int(result.get("deleted_chapter_count") or 0)
            return f"成功删除第{volume_number}卷大纲（同时删除关联细纲 {deleted_chapter_count} 章）"
        except Exception as e:
            return f"删除分卷大纲失败: {str(e)}"


@tool
def get_chapter_outline_tool(novel_id: str, chapter_number: int) -> str:
    """
    获取指定章节细纲（L3）。

    参数：
    - novel_id: 小说ID
    - chapter_number: 章节号
    """
    from app.services.outline_service import OutlineService
    import asyncio
    import json

    with SessionLocal() as db:
        try:
            service = OutlineService(db, novel_id)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                chapter = loop.run_until_complete(service.get_chapter_outline(chapter_number))
            finally:
                loop.close()

            if not chapter:
                return f"未找到第{chapter_number}章细纲"

            payload = {
                "id": chapter.id,
                "chapter_number": chapter.chapter_number,
                "title": chapter.title,
                "summary": chapter.summary,
                "word_budget": chapter.word_budget,
                "chapter_goals": chapter.chapter_goals or [],
                "beats": chapter.beats or [],
                "foreshadow_actions": chapter.foreshadow_actions or {},
                "involved_characters": chapter.involved_characters or [],
                "scenes": chapter.scenes or [],
                "status": chapter.status,
            }
            return json.dumps(payload, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"获取章节细纲失败: {str(e)}"


@tool
def update_chapter_outline_tool(novel_id: str, chapter_number: int, patch_json: str) -> str:
    """
    更新章节细纲（L3）。

    参数：
    - novel_id: 小说ID
    - chapter_number: 章节号
    - patch_json: 需要更新的字段 JSON
    """
    from app.services.outline_service import OutlineService
    import asyncio
    import json

    with SessionLocal() as db:
        try:
            payload = json.loads(patch_json) if isinstance(patch_json, str) else patch_json
            if not isinstance(payload, dict):
                return "更新章节细纲失败: patch_json 必须是 JSON 对象"

            service = OutlineService(db, novel_id)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                updated = loop.run_until_complete(service.update_chapter_outline(chapter_number, **payload))
            finally:
                loop.close()

            if not updated:
                return f"更新章节细纲失败: 未找到第{chapter_number}章"
            return f"成功更新第{chapter_number}章细纲(ID: {updated.id})"
        except Exception as e:
            return f"更新章节细纲失败: {str(e)}"


@tool
def delete_chapter_outline_tool(novel_id: str, chapter_number: int) -> str:
    """
    删除章节细纲（L3）。

    参数：
    - novel_id: 小说ID
    - chapter_number: 章节号
    """
    from app.services.outline_service import OutlineService
    import asyncio

    with SessionLocal() as db:
        try:
            service = OutlineService(db, novel_id)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                success = loop.run_until_complete(service.delete_chapter_outline(chapter_number))
            finally:
                loop.close()

            if not success:
                return f"删除章节细纲失败: 未找到第{chapter_number}章"
            return f"成功删除第{chapter_number}章细纲"
        except Exception as e:
            return f"删除章节细纲失败: {str(e)}"


@tool
def generate_chapter_beat_sheet_tool(
    novel_id: str,
    chapter_number: int,
    main_event: str,
    characters: str = None,
    word_budget: int = 3000,
    foreshadow_actions: str = None
) -> str:
    """
    生成章节Beat Sheet（细纲）。

    参数：
    - novel_id: 小说ID
    - chapter_number: 章节号
    - main_event: 主要事件
    - characters: 出场角色，用逗号分隔
    - word_budget: 字数预算
    - foreshadow_actions: 伏笔动作（埋设/强化/回收），用分号分隔

    使用场景：
    - Planner为章节生成细纲
    - Writer写作前获取详细指导
    """
    from app.services.chapter_workflow import BeatSheetService, PreflightService
    import asyncio

    with SessionLocal() as db:
        try:
            characters_list = [c.strip() for c in characters.split(',')] if characters else []
            foreshadow_list = [f.strip() for f in foreshadow_actions.split(';')] if foreshadow_actions else []

            # 使用 BeatSheetService 生成 Beat Sheet
            preflight = PreflightService(db, novel_id)
            beat_service = BeatSheetService(db, novel_id)

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                # 先获取上下文
                context_bundle = loop.run_until_complete(
                    preflight.execute(chapter_number, word_budget)
                )

                # 生成 Beat Sheet
                beat_sheet = loop.run_until_complete(
                    beat_service.generate(context_bundle, main_event)
                )
            finally:
                loop.close()

            result = [
                f"--- 第{chapter_number}章 Beat Sheet ---",
                f"主要事件: {main_event}",
                f"字数预算: {word_budget}",
                "",
            ]

            for beat in beat_sheet:
                result.append(f"Beat {beat.get('beat_index', 1)}: {beat.get('title', '未命名')}")
                result.append(f"  情绪节拍: {beat.get('emotion_beat', 'neutral')}")
                result.append(f"  字数预算: {beat.get('target_words', 0)}")
                if beat.get('foreshadow_note'):
                    result.append(f"  伏笔动作: {beat.get('foreshadow_note')}")
                result.append("")

            return "\n".join(result)
        except Exception as e:
            return f"生成Beat Sheet失败: {str(e)}"


# --- Creation Progress Tools (创作流程检查) ---

@tool
def check_writing_readiness_tool(novel_id: str) -> str:
    """
    检查小说是否准备好写章节。

    检查内容：
    - 是否有大纲
    - 是否有角色设定
    - 是否有世界观设定
    - 是否有分卷结构

    使用场景：
    - 在开始写章节前调用
    - 确认创作前置条件
    """
    with SessionLocal() as db:
        try:
            from app.services.novel_service import novel_service
            from app.services.character_service import character_service
            from app.services.volume_service import volume_service
            from app.services.world_service import WorldService

            # 获取小说信息
            novel = novel_service.get_novel_by_id_only(db, novel_id)
            if not novel:
                return "小说不存在。"

            # 检查各项条件
            checks = {
                "大纲": bool(novel.outline),
                "角色": len(character_service.get_characters_by_novel_id(db, novel_id)) > 0,
                "世界观": len(WorldService(db).get_all_categories(novel_id)) > 0,
                "分卷": len(volume_service.get_volumes_by_novel_id(db, novel_id)) > 0
            }

            # 生成报告
            lines = [
                f"=== 创作准备检查 ===",
                f"小说: {novel.title}",
                ""
            ]

            all_ready = True
            for item, passed in checks.items():
                status = "✓ 已完成" if passed else "✗ 未完成"
                lines.append(f"{item}: {status}")
                if not passed:
                    all_ready = False

            lines.append("")

            if all_ready:
                lines.append("✓ 创作准备完成，可以开始写章节！")
                lines.append("建议：先调用 preflight_tool 获取写前约束包")
            else:
                lines.append("✗ 创作准备未完成，请先完成以下工作：")
                if not checks["大纲"]:
                    lines.append("  - 使用 create_master_outline_tool 创建大纲")
                if not checks["角色"]:
                    lines.append("  - 使用 create_character_tool 创建角色")
                if not checks["世界观"]:
                    lines.append("  - 使用 create_world_entry_tool 创建世界观设定")
                if not checks["分卷"]:
                    lines.append("  - 使用 create_volume_tool 创建分卷")

            return "\n".join(lines)
        except Exception as e:
            return f"检查失败: {str(e)}"


@tool
def get_creation_progress_tool(novel_id: str) -> str:
    """
    获取小说创作进度。

    返回：
    - 大纲完成度
    - 角色数量
    - 世界观条目数
    - 章节数量和总字数
    - 当前建议的下一步操作
    """
    with SessionLocal() as db:
        try:
            from app.services.novel_service import novel_service
            from app.services.character_service import character_service
            from app.services.volume_service import volume_service
            from app.services.chapter_service import chapter_service
            from app.services.world_service import WorldService

            novel = novel_service.get_novel_by_id_only(db, novel_id)
            if not novel:
                return "小说不存在。"

            # 统计各项数据
            has_outline = bool(novel.outline)
            characters = character_service.get_characters_by_novel_id(db, novel_id)
            volumes = volume_service.get_volumes_by_novel_id(db, novel_id)
            world_categories = WorldService(db).get_all_categories(novel_id)

            total_chapters = 0
            total_words = 0
            for vol in volumes:
                chapters = chapter_service.get_chapters_by_volume(db, vol.id)
                total_chapters += len(chapters)
                total_words += sum(ch.word_count or 0 for ch in chapters)

            # 确定当前阶段
            if not has_outline:
                stage = "大纲阶段"
                next_step = "请先创建小说大纲，使用 create_master_outline_tool"
            elif len(characters) == 0:
                stage = "角色阶段"
                next_step = "请创建主要角色，使用 create_character_tool"
            elif len(world_categories) == 0:
                stage = "世界观阶段"
                next_step = "请创建世界观设定，使用 create_world_entry_tool"
            elif len(volumes) == 0:
                stage = "分卷阶段"
                next_step = "请创建分卷结构，使用 create_volume_tool"
            else:
                stage = "写作阶段"
                next_step = "可以开始写作章节！使用 preflight_tool 获取写前准备"

            # 生成报告
            lines = [
                f"=== 创作进度报告 ===",
                f"小说: {novel.title}",
                f"当前阶段: {stage}",
                "",
                "--- 完成情况 ---",
                f"大纲: {'✓ 已完成' if has_outline else '✗ 未完成'}",
                f"角色: {len(characters)} 个",
                f"世界观: {sum(len(c.entries) for c in world_categories)} 条",
                f"分卷: {len(volumes)} 卷",
                f"章节: {total_chapters} 章",
                f"总字数: {total_words:,} 字",
                "",
                f"--- 建议下一步 ---",
                next_step
            ]

            return "\n".join(lines)
        except Exception as e:
            return f"获取进度失败: {str(e)}"


# Tool collections
TECHNIQUE_TOOLS_IMPL = [
    recommend_techniques_tool,
    create_technique_tool,
]

MATERIAL_TOOLS_IMPL = [
    recommend_materials_tool,
    create_material_tool,
]

RESEARCHER_TOOLS_IMPL = [
    tvly_web_search_tool,
    web_search_tool,
    detect_knowledge_gap_tool,
]

COOL_POINT_TOOLS_IMPL = [
    get_cool_point_suggestions_tool,
    create_cool_point_tool,
]

STYLE_APPLICATION_TOOLS_IMPL = [
    apply_style_to_content_tool,
    analyze_writing_style_tool,
    select_preset_style_tool,
    list_available_styles_tool,
]

OUTLINE_ADVANCED_TOOLS_IMPL = [
    create_master_outline_tool,
    update_master_outline_tool,
    delete_master_outline_tool,
    calculate_outline_structure_tool,
    create_volume_outline_tool,
    update_volume_outline_tool,
    delete_volume_outline_tool,
    generate_volume_outline_incremental_tool,
    get_master_outline_tool,
    list_volume_outlines_tool,
    get_chapter_outline_tool,
    update_chapter_outline_tool,
    delete_chapter_outline_tool,
    generate_chapter_beat_sheet_tool,
]

NOVEL_MANAGEMENT_TOOLS = [
    list_novels_tool,
    create_novel_tool,
    delete_novel_tool,
    generate_novel_cover_tool,
    # 创作进度工具
    check_writing_readiness_tool,
    get_creation_progress_tool,
]

# Combine for ALL_TOOLS
ALL_TOOLS_LIST = (
    OUTLINE_TOOLS +
    WORLD_TOOLS +
    CHARACTER_TOOLS +
    PLANNER_TOOLS +
    WRITER_TOOLS +
    REVIEWER_TOOLS +
    EDITOR_TOOLS +
    STYLE_TOOLS_IMPL +
    STYLE_APPLICATION_TOOLS_IMPL +  # 新增：风格应用工具
    INSPIRATION_TOOLS_IMPL +
    TECHNIQUE_TOOLS_IMPL +  # 新增：技巧库工具
    MATERIAL_TOOLS_IMPL +  # 新增：素材库工具
    RESEARCHER_TOOLS_IMPL +  # 新增：研究者搜索工具
    COOL_POINT_TOOLS_IMPL +  # 新增：爽点规划工具
    OUTLINE_ADVANCED_TOOLS_IMPL +  # 新增：三级大纲工具
    NOVEL_MANAGEMENT_TOOLS +
    STATISTICS_TOOLS_IMPL
)

ALL_TOOLS = []
_seen_tools = set()
for t in ALL_TOOLS_LIST:
    if t.name not in _seen_tools:
        ALL_TOOLS.append(t)
        _seen_tools.add(t.name)
