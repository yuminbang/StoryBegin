from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from app.services.llm_service import llm_service
from app.services.chapter_service import chapter_service
from app.services.character_service import get_characters_by_novel
from app.services.world_service import get_world_maps_by_novel, get_nodes_by_map
from app.services.novel_service import novel_service
from app.services.author_style_service import author_style_service
from app.models.admin import SystemConfig, PromptTemplate
from app.models.chapter import Chapter
from app.models.technique import Technique
import json
import logging

logger = logging.getLogger(__name__)

class WritingService:
    def _get_system_config(self, db: Session, key: str, default: str) -> str:
        config = db.query(SystemConfig).filter(SystemConfig.key == key).first()
        return config.value if config else default

    def _format_outline(self, outline_data: Any) -> str:
        """Helper to format outline JSON into readable string"""
        if not outline_data:
            return "暂无大纲"
        
        # If it's a string, try to parse it as JSON first
        if isinstance(outline_data, str):
            try:
                parsed = json.loads(outline_data)
                if isinstance(parsed, (list, dict)):
                    outline_data = parsed
                else:
                    return outline_data
            except json.JSONDecodeError:
                return outline_data
            
        # Handle React Flow graph structure
        if isinstance(outline_data, dict) and 'nodes' in outline_data and 'edges' in outline_data:
            nodes = outline_data.get('nodes', [])
            edges = outline_data.get('edges', [])
            
            if not nodes:
                return "大纲为空"

            # 1. Build Node Map and Adjacency List
            node_map = {n['id']: n for n in nodes}
            adj_list = {n['id']: [] for n in nodes}
            in_degree = {n['id']: 0 for n in nodes}
            
            for edge in edges:
                src = edge['source']
                tgt = edge['target']
                if src in adj_list and tgt in in_degree:
                    adj_list[src].append(tgt)
                    in_degree[tgt] += 1
            
            # 2. Sort children by position (top to bottom, left to right) if possible
            def get_pos(nid):
                pos = node_map[nid].get('position', {'x': 0, 'y': 0})
                return (pos.get('y', 0), pos.get('x', 0))

            for nid in adj_list:
                adj_list[nid].sort(key=get_pos)

            # 3. Find Roots (in-degree 0)
            roots = [n['id'] for n in nodes if in_degree[n['id']] == 0]
            roots.sort(key=get_pos)

            # 4. Traverse and Format
            result_lines = []
            
            def traverse(node_id, depth):
                node = node_map[node_id]
                data = node.get('data', {})
                label = data.get('label', '') if isinstance(data, dict) else ''
                if not label:
                    label = node.get('label', 'Unknown')
                    
                node_type = node.get('type', 'default')
                if node_type == 'default' and isinstance(data, dict):
                     node_type = data.get('type', 'default')

                # Format based on type/depth
                indent = "  " * depth
                icon = ""
                if node_type == 'root':
                    icon = "📚 "
                elif node_type == 'chapter':
                    icon = "📂 "
                elif node_type == 'note':
                    icon = "📝 "
                
                result_lines.append(f"{indent}- {icon}{label}")
                
                for child_id in adj_list[node_id]:
                    traverse(child_id, depth + 1)

            for root_id in roots:
                traverse(root_id, 0)
                
            return "\n".join(result_lines)
            
        if isinstance(outline_data, list):
            # Assume list of strings or dicts
            result = ""
            for item in outline_data:
                if isinstance(item, dict):
                    # Try common keys
                    title = item.get('title', '')
                    summary = item.get('summary', '') or item.get('description', '') or item.get('content', '')
                    result += f"- {title}: {summary}\n"
                else:
                    result += f"- {str(item)}\n"
            return result
            
        if isinstance(outline_data, dict):
            # Key-Value pairs
            result = ""
            for k, v in outline_data.items():
                result += f"- **{k}**: {v}\n"
            return result
            
        return str(outline_data)

    def _get_memory_tier_global(self, db: Session, novel_id: str, user_id: str) -> str:
        # 1. Outline
        novel = novel_service.get_novel(db, novel_id, user_id)
        outline_str = "暂无大纲"
        if novel and novel.outline:
            outline_str = self._format_outline(novel.outline)
        
        # 2. Characters
        characters, _ = get_characters_by_novel(db, novel_id)
        chars_str = ""
        for char in characters:
            chars_str += f"- {char.name} ({char.role}): {char.description}\n"
        
        # 3. Worldview
        maps = get_world_maps_by_novel(db, novel_id)
        world_str = ""
        for m in maps:
            world_str += f"Map: {m.name} - {m.description}\n"
            nodes = get_nodes_by_map(db, m.id)
            for node in nodes:
                world_str += f"  - {node.name} ({node.type}): {node.description}\n"

        return f"""
### 🌍 全局记忆层 (核心设定)
**大纲设定**:
{outline_str}

**人物档案**:
{chars_str}

**世界观设定**:
{world_str}
"""

    def _get_memory_tier_chapter(self, db: Session, chapter_id: str) -> str:
        limit = int(self._get_system_config(db, "writing_context_recent_chapters", "10"))
        # Get previous chapters (closest first), need to reverse for chronological order
        prev_chapters = chapter_service.get_previous_chapters(db, chapter_id, limit)
        prev_chapters.reverse() # Oldest to Newest
        
        summaries = ""
        for ch in prev_chapters:
            summary = ch.summary if ch.summary else "No summary available."
            summaries += f"- Chapter {ch.order} {ch.title}: {summary}\n"
            
        return f"""
### 📖 章节记忆层 (近期剧情)
{summaries}
"""

    def _get_memory_tier_realtime(self, db: Session, chapter_id: str) -> str:
        limit = int(self._get_system_config(db, "writing_context_realtime_chapters", "2"))
        prev_chapters = chapter_service.get_previous_chapters(db, chapter_id, limit)
        prev_chapters.reverse()
        
        content = ""
        for ch in prev_chapters:
            content += f"--- Chapter {ch.order} {ch.title} ---\n{ch.content}\n"
            
        return f"""
### ⚡️ 实时上下文 (当前语境)
{content}
"""

    def _get_prompt_content(self, db: Session, prompt_name: str, default_content: str) -> str:
        prompt_template = db.query(PromptTemplate).filter(PromptTemplate.name == prompt_name).first()
        if prompt_template:
            if prompt_template.active_language == "en":
                return prompt_template.en_content or prompt_template.content or prompt_template.zh_content
            else:
                return prompt_template.zh_content or prompt_template.content or prompt_template.en_content
        return default_content

    def _get_active_techniques(self, db: Session) -> str:
        techniques = db.query(Technique).filter(Technique.is_active == True).all()
        if not techniques:
            return ""
        
        tech_str = ""
        for i, tech in enumerate(techniques, 1):
            tech_str += f"{i}. **{tech.title}**: {tech.content}\n"
            
        return f"\n### 🛠️ 启用的写作技巧 (必须应用)\n用户指定了以下写作技巧，请在写作中重点应用：\n{tech_str}\n"

    def construct_writing_prompt(
        self,
        db: Session,
        novel_id: str,
        user_id: str,
        chapter_id: str,
        writing_type: str,
        style_id: Optional[str] = None,
        current_content: Optional[str] = None
    ) -> str:
        # 3. Get Specific Prompt based on Type (Moved up to check type first)
        prompt_name = ""
        default_prompt = ""
        
        if writing_type == "continue":
            prompt_name = "writing_continue_prompt"
            default_prompt = """You are a professional novelist. Continue the story based on the context."""
        elif writing_type == "optimize":
            prompt_name = "writing_optimize_prompt"
            default_prompt = """You are a senior novel editor. Optimize the provided chapter draft."""
        elif writing_type == "instruction_edit":
            prompt_name = "writing_instruction_edit_prompt"
            default_prompt = """你是一位专业的文学编辑。你的任务是根据用户的【修改指令】优化给定的【章节草稿】。

⚠️ **重要原则**：
1. **完整性**：必须输出修改后的**完整全文**，严禁只输出修改片段，严禁擅自删减未涉及的剧情。
2. **精准性**：严格执行用户的修改指令（如“增加环境描写”、“让对话更幽默”等）。
3. **原汁原味**：对于用户未要求修改的部分，应保留原文的风格和内容。

请直接输出修改后的完整正文。"""
        else:
            # Fallback
            prompt_name = "writing_assistant_role" 
            default_prompt = """You are a helpful novel writing assistant."""

        system_prompt_core = self._get_prompt_content(db, prompt_name, default_prompt)
        
        # 2.2 Get Current Chapter Info
        current_chapter = chapter_service.get_chapter(db, chapter_id)
        chapter_info = f"**当前章节标题**: {current_chapter.title}" if current_chapter else ""

        # Special handling for instruction_edit: ONLY current chapter content
        if writing_type == "instruction_edit":
             return f"""
{system_prompt_core}

### 📝 待修改草稿
{current_content or '（无内容）'}
"""
        else:
            # 1. Assemble Memory
            global_mem = self._get_memory_tier_global(db, novel_id, user_id)
            chapter_mem = self._get_memory_tier_chapter(db, chapter_id)
            realtime_mem = self._get_memory_tier_realtime(db, chapter_id)
            
            full_memory = f"{global_mem}\n{chapter_mem}\n{realtime_mem}"
        
        # 2. Get Writing Style
        style_def = ""
        if style_id:
            style = author_style_service.get_style(db, style_id)
            if style and style.generated_prompt:
                style_def = f"### ✍️ 写作风格指南\n{style.generated_prompt}"

        # 2.1 Get Active Techniques
        techniques_def = self._get_active_techniques(db)

        # 4. Construct Final System Prompt
        return f"""
{system_prompt_core}

{chapter_info}

## 🧠 记忆上下文
{full_memory}

{style_def}

{techniques_def}
"""

    def construct_recommendation_prompt(
        self,
        db: Session,
        novel_id: str,
        user_id: str,
        chapter_id: str,
        current_content: str
    ) -> str:
        # Assemble memory
        global_mem = self._get_memory_tier_global(db, novel_id, user_id)
        chapter_mem = self._get_memory_tier_chapter(db, chapter_id)
        
        full_memory = f"{global_mem}\n{chapter_mem}"
        
        # Get Active Techniques
        techniques_def = self._get_active_techniques(db)
        
        # Get Current Chapter Info
        current_chapter = chapter_service.get_chapter(db, chapter_id)
        chapter_info = f"**当前章节标题**: {current_chapter.title}" if current_chapter else ""
        
        # Get Prompt
        prompt_name = "writing_recommend_prompt"
        default_prompt = """You are a literary critic. Analyze the content and provide recommendations and plot ideas."""
        system_prompt_core = self._get_prompt_content(db, prompt_name, default_prompt)
        
        return f"""
{system_prompt_core}

{chapter_info}

## 🧠 记忆上下文
{full_memory}

### 📝 当前章节草稿
{current_content}

{techniques_def}
"""

    async def generate_content(
        self, 
        db: Session, 
        novel_id: str, 
        user_id: str,
        chapter_id: str, 
        user_instruction: str, 
        writing_type: str, # "continue", "optimize"
        style_id: Optional[str] = None,
        current_content: Optional[str] = None # Added
    ) -> str:
        
        system_prompt = self.construct_writing_prompt(
            db, 
            novel_id, 
            user_id,
            chapter_id, 
            writing_type, 
            style_id, 
            current_content
        )
        
        # 5. Call LLM
        return await llm_service.generate_response(
            user_input=user_instruction, # This contains the draft text or specific instruction
            system_prompt=system_prompt,
            db=db,
            user_id=user_id
        )

    async def generate_content_stream(
        self, 
        db: Session, 
        novel_id: str, 
        user_id: str,
        chapter_id: str, 
        user_instruction: str, 
        writing_type: str, # "continue", "optimize"
        style_id: Optional[str] = None,
        current_content: Optional[str] = None # Added
    ):
        system_prompt = self.construct_writing_prompt(
            db, 
            novel_id, 
            user_id,
            chapter_id, 
            writing_type, 
            style_id, 
            current_content
        )
        
        # 5. Call LLM Stream
        async for chunk in llm_service.generate_response_stream(
            user_input=user_instruction,
            system_prompt=system_prompt,
            db=db,
            user_id=user_id
        ):
            yield chunk

    async def get_recommendations(self, db: Session, novel_id: str, user_id: str, chapter_id: str, current_content: str) -> str:
        system_prompt = self.construct_recommendation_prompt(db, novel_id, user_id, chapter_id, current_content)
        return await llm_service.generate_response(
            user_input="Please analyze and provide recommendations.",
            system_prompt=system_prompt,
            db=db,
            user_id=user_id
        )

    async def get_recommendations_stream(self, db: Session, novel_id: str, user_id: str, chapter_id: str, current_content: str):
        system_prompt = self.construct_recommendation_prompt(db, novel_id, user_id, chapter_id, current_content)
        async for chunk in llm_service.generate_response_stream(
            user_input="Please analyze and provide recommendations.",
            system_prompt=system_prompt,
            db=db,
            user_id=user_id
        ):
            yield chunk

writing_service = WritingService()
