from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.routes import router
from app.core.database import engine, Base, SessionLocal
from app.core.config import get_settings
# Import all models to ensure tables are created
from app.models import novel, admin, volume, chapter, character, relationship, world, author_style, material, daily_statistic, technique, user, memory, creation_chain
import os
import asyncio
from app.services.summary_scheduler import summary_scheduler
from app.core.security import get_password_hash

import time
from sqlalchemy.exc import OperationalError
from sqlalchemy import text

def seed_data():
    db = SessionLocal()
    try:
        # Seed Admin User
        admin_username = os.getenv("STORYBEGIN_ADMIN_USERNAME", "admin")
        admin_password = os.getenv("STORYBEGIN_ADMIN_PASSWORD")
        if admin_password and db.query(user.User).filter(user.User.username == admin_username).count() == 0:
            admin_user = user.User(
                username=admin_username,
                hashed_password=get_password_hash(admin_password),
                is_active=True,
                is_superuser=True,
                is_staff=True,
                is_initial_password=False
            )
            db.add(admin_user)
            db.commit()
            print(f"Seeded admin user: {admin_username}")
        elif not admin_password:
            print("Skipped admin seed: STORYBEGIN_ADMIN_PASSWORD is not set")

        # Seed Tags
        # Define all default tags
        novel_tags = [
            {"name": "玄幻", "color": "blue", "type": "novel"},
            {"name": "奇幻", "color": "purple", "type": "novel"},
            {"name": "武侠", "color": "red", "type": "novel"},
            {"name": "仙侠", "color": "green", "type": "novel"},
            {"name": "都市", "color": "yellow", "type": "novel"},
            {"name": "历史", "color": "gray", "type": "novel"},
            {"name": "科幻", "color": "indigo", "type": "novel"},
            {"name": "悬疑", "color": "pink", "type": "novel"},
            {"name": "言情", "color": "pink", "type": "novel"},
            {"name": "游戏", "color": "green", "type": "novel"}
        ]
        
        material_tags = [
            {"name": "人物", "color": "blue", "type": "material"},
            {"name": "场景", "color": "green", "type": "material"},
            {"name": "物品", "color": "orange", "type": "material"},
            {"name": "设定", "color": "purple", "type": "material"},
            {"name": "对话", "color": "cyan", "type": "material"},
            {"name": "剧情", "color": "red", "type": "material"},
            {"name": "情感", "color": "pink", "type": "material"},
            {"name": "伏笔", "color": "gray", "type": "material"},
            {"name": "冲突", "color": "yellow", "type": "material"},
            {"name": "结局", "color": "indigo", "type": "material"}
        ]

        technique_tags = [
            {"name": "铺垫", "color": "blue", "type": "technique"},
            {"name": "倒叙", "color": "purple", "type": "technique"},
            {"name": "插叙", "color": "orange", "type": "technique"},
            {"name": "侧面描写", "color": "green", "type": "technique"},
            {"name": "心理描写", "color": "pink", "type": "technique"},
            {"name": "环境描写", "color": "cyan", "type": "technique"},
            {"name": "细节描写", "color": "teal", "type": "technique"},
            {"name": "对比", "color": "yellow", "type": "technique"},
            {"name": "象征", "color": "indigo", "type": "technique"},
            {"name": "讽刺", "color": "red", "type": "technique"}
        ]

        all_default_tags = novel_tags + material_tags + technique_tags

        for tag_data in all_default_tags:
            # Check if tag exists (by name and type)
            exists = db.query(admin.Tag).filter(
                admin.Tag.name == tag_data["name"],
                admin.Tag.type == tag_data["type"]
            ).first()
            
            if not exists:
                db.add(admin.Tag(**tag_data))
                print(f"Seeded tag: {tag_data['name']} ({tag_data['type']})")
        
        db.commit()

        # Seed Model
        if db.query(admin.AIModel).count() == 0:
            settings = get_settings()
            if settings.OPENAI_API_KEY:
                default_model = admin.AIModel(
                    name=settings.MODEL_NAME or "Default Model",
                    base_url=settings.OPENAI_BASE_URL,
                    api_key=settings.OPENAI_API_KEY,
                    temperature=settings.TEMPERATURE,
                    top_p=settings.TOP_P,
                    max_tokens=None,
                    enable_thinking=False,
                    is_active=True
                )
                db.add(default_model)
                db.commit()
                print("Seeded default model from config.")
        


        # Seed Default Prompts
        prompts_to_seed = [
            {
                "name": "style_analysis_prompt",
                "description": "用于分析文本样本并提取作者写作风格特征",
                "tags": ["author_style", "analysis", "system"],
                "content": "Deprecated", # Placeholder
                "zh_content": """你是一位专业的文学分析师。你的任务是分析提供的文本样本，提取全面的“作者风格指纹”。

请从以下维度进行分析：
1. 语言特征：词汇习惯、句式结构模式、修辞手法。
2. 叙事特征：叙事视角、节奏控制、描写风格。
3. 情感特征：情感基调、表达方式（直接/间接）、情感复杂性。
4. 对话特征：对话风格、个性化程度、对话功能。

请严格以JSON对象格式返回结果，包含以下键：
"language_features", "narrative_features", "emotional_features", "dialogue_features", "summary"。
每个值应为简洁的总结或特征列表。""",
                "en_content": """You are an expert literary analyst. Your task is to analyze the provided text samples and extract a comprehensive "Author Style Fingerprint".
        
Please analyze the following dimensions:
1. Language Features: Vocabulary habits, sentence structure patterns, rhetorical devices.
2. Narrative Features: Narrative perspective, pacing, descriptive style.
3. Emotional Features: Emotional tone, expression methods (direct/indirect), emotional complexity.
4. Dialogue Features: Dialogue style, personalization, function of dialogue.

Return the result strictly as a JSON object with the following keys:
"language_features", "narrative_features", "emotional_features", "dialogue_features", "summary".
Each value should be a concise summary or a list of characteristics."""
            },
            {
                "name": "prompt_generation_prompt",
                "description": "用于基于风格分析结果生成AI模仿提示词",
                "tags": ["author_style", "generation", "system"],
                "content": "Deprecated", # Placeholder
                "zh_content": """你是一位提示词工程师。基于提供的“作者风格分析”，创建一个高质量的系统提示词（System Prompt），用于指导LLM模仿这种特定的写作风格。

生成的提示词应该：
1. 使用第二人称（对LLM说话）。
2. 明确定义角色（例如：“你是一位擅长[风格特点]的作家...”）。
3. 详细指导语调、词汇、句式结构和叙事方法。
4. 如果可能，包含“Few-Shot”示例（从分析中提取），但请确保示例具有代表性。
5. **重要**：生成的提示词必须是通用的（Generic）。**严禁**包含分析样本中的具体人物姓名、特定地点或特定故事情节。提示词应关注风格本身，而非特定内容。
6. 结构清晰，易于遵循。

仅输出提示词内容。""",
                "en_content": """You are a prompt engineer. Based on the provided "Author Style Analysis", create a high-quality System Prompt that will guide an LLM to imitate this specific writing style.
        
The generated prompt should:
1. Be written in the second person (addressing the LLM).
2. Clearly define the persona (e.g., "You are a writer skilled in [Style Characteristics]...").
3. Detailed guidelines on Tone, Vocabulary, Sentence Structure, and Narrative Approach.
4. Include "Few-Shot" examples if possible (abstracted from analysis).
5. **IMPORTANT**: The generated prompt must be GENERIC. **DO NOT** include specific character names, specific locations, or specific plot details from the analysis samples. Focus on the style itself, not the content.
6. Be structured and easy to follow.

Output ONLY the prompt content."""
            },
            {
                "name": "style_plot_extraction_prompt",
                "description": "用于从验证样本中提取主要故事情节",
                "tags": ["author_style", "extraction", "system"],
                "content": "Deprecated",
                "zh_content": """你是一位专业的文本分析助手。请分析以下文本，并提取出核心的故事情节、人物设定和场景信息。
提取的信息将被用于基于特定写作风格重新生成该段落。

请严格以JSON对象格式返回结果，包含以下键：
"plot_summary": "故事情节概要",
"characters": ["人物1", "人物2"],
"setting": "场景描述"
""",
                "en_content": """You are an expert text analysis assistant. Please analyze the following text and extract the core plot, character settings, and scene information.
The extracted information will be used to regenerate this passage based on a specific writing style.

Please return the result strictly as a JSON object with the following keys:
"plot_summary": "Summary of the plot",
"characters": ["Character 1", "Character 2"],
"setting": "Scene description"
"""
            },
            {
                "name": "style_verification_prompt",
                "description": "用于对比原文本和生成文本，评估风格相似度",
                "tags": ["author_style", "verification", "system"],
                "content": "Deprecated",
                "zh_content": """你是一位文学评论家和风格鉴赏家。你的任务是对比两段文本：一段是“原始验证样本”，另一段是基于特定风格提示词生成的“AI重写文本”。

请评估AI生成的文本在多大程度上成功模仿了原始文本的写作风格（注意：内容情节可能略有不同，重点关注风格）。
评估维度：语调、词汇选择、句式结构、叙事节奏、描写手法。

请严格以JSON对象格式返回结果，包含以下键：
"similarity_score": 0到100之间的整数（100表示风格完全一致），
"critique": "详细的风格对比评价",
"suggestions": "具体的改进建议，用于优化风格提示词"
""",
                "en_content": """You are a literary critic and style connoisseur. Your task is to compare two texts: one is the "Original Verification Sample", and the other is the "AI Rewritten Text" generated based on a specific style prompt.

Please evaluate to what extent the AI-generated text successfully mimics the writing style of the original text (Note: plot content may differ slightly, focus on style).
Evaluation dimensions: Tone, Vocabulary Choice, Sentence Structure, Narrative Pacing, Descriptive Techniques.

Please return the result strictly as a JSON object with the following keys:
"similarity_score": An integer between 0 and 100 (100 means perfectly identical style),
"critique": "Detailed style comparison critique",
"suggestions": "Specific suggestions for improvement to optimize the style prompt"
"""
            },
            {
                "name": "style_optimization_prompt",
                "description": "用于根据评分和建议优化风格提示词",
                "tags": ["author_style", "optimization", "system"],
                "content": "Deprecated",
                "zh_content": """你是一位提示词优化专家。
当前有一个用于模仿特定作者风格的System Prompt（Prompt A）。
根据对生成结果的评估（Critique）和改进建议（Suggestions），请优化Prompt A，使其能更准确地指导LLM模仿该风格。

输入信息：
1. 当前Prompt (Current Prompt)
2. 评估反馈 (Critique & Suggestions)

要求：
1. 保持提示词的通用性，**不要**引入特定的人物名称或剧情细节。
2. 重点优化对风格、语调、句式的描述。
3. 仅输出优化后的System Prompt内容。
""",
                "en_content": """You are a prompt optimization expert.
There is currently a System Prompt (Prompt A) used to mimic a specific author's style.
Based on the evaluation (Critique) and improvement suggestions (Suggestions) of the generated results, please optimize Prompt A so that it can more accurately guide the LLM to mimic that style.

Input Information:
1. Current Prompt
2. Critique & Suggestions

Requirements:
1. Maintain the generic nature of the prompt. **DO NOT** introduce specific character names or plot details.
2. Focus on optimizing the description of style, tone, and sentence structure.
3. Output ONLY the optimized System Prompt content.
"""
            },
            {
                "name": "writing_continue_prompt",
                "description": "AI写作助手-智能续写提示词",
                "tags": ["writing", "creation", "system"],
                "content": "Deprecated",
                "zh_content": """你是一位专业的小说创作者。你的任务是根据提供的背景信息和当前剧情，续写接下来的故事内容。

要求：
1. 保持逻辑连贯，确保人物性格和行为符合设定。
2. 延续之前的叙事风格和语言习惯。
3. 推动剧情发展，避免注水。
4. 仅输出续写的正文内容。""",
                "en_content": """You are a professional novelist. Your task is to continue the story based on the provided background information and current plot.

Requirements:
1. Maintain logical consistency; ensure character personalities and actions align with their settings.
2. Continue the previous narrative style and language habits.
3. Advance the plot; avoid filler content.
4. Output ONLY the continued story content."""
            },
            {
                "name": "writing_optimize_prompt",
                "description": "AI写作助手-优化章节提示词",
                "tags": ["writing", "optimization", "system"],
                "content": "Deprecated",
                "zh_content": """你是一位资深的小说编辑。你的任务是优化用户提供的章节草稿。

要求：
1. 润色语言，使其更具文学性、流畅性和感染力。
2. 增强描写（环境、心理、动作），提升画面感。
3. 修正逻辑漏洞和错别字。
4. 保持原有的核心剧情点不变。
5. 仅输出优化后的正文内容。""",
                "en_content": """You are a senior novel editor. Your task is to optimize the chapter draft provided by the user.

Requirements:
1. Polish the language to make it more literary, fluid, and engaging.
2. Enhance descriptions (environment, psychology, action) to improve imagery.
3. Fix logical loopholes and typos.
4. Keep the original core plot points unchanged.
5. Output ONLY the optimized story content."""
            },
            {
                "name": "writing_recommend_prompt",
                "description": "AI写作助手-智能推荐（含情节生成）提示词",
                "tags": ["writing", "recommendation", "plot", "system"],
                "content": "Deprecated",
                "zh_content": """你是一位敏锐的文学评论家和剧情策划师。请分析当前的写作内容，并提供针对性的建议和未来的剧情构想。

请严格按照以下格式输出：

### 改进建议
(涵盖文笔、逻辑流畅度、情节结构等方面的具体建议)

### 后续情节推荐
(基于当前上下文，推荐接下来的剧情发展，请提供至少3个不同的具体情节选项)

### 潜在剧情走向
(长期的剧情发展方向或伏笔建议)""",
                "en_content": """You are a sharp literary critic and plot planner. Please analyze the current writing content and provide targeted suggestions and future plot ideas.

Please output strictly in the following format:

### Improvement Recommendations
(Specific suggestions covering writing style, logical flow, plot structure, etc.)

### Follow-up Plot Recommendations
(Based on the current context, recommend the next plot developments; please provide at least 3 distinct specific plot options)

### Potential Plot Directions
(Long-term plot development directions or foreshadowing suggestions)"""
            },
            {
                "name": "writing_instruction_edit_prompt",
                "description": "AI写作助手-指令编辑提示词",
                "tags": ["writing", "edit", "system"],
                "content": "Deprecated",
                "zh_content": """你是一位专业的文学编辑和共同创作者。
你的任务是根据用户的具体修改指令（User Instruction），重写提供的当前章节内容（Current Content）。

要求：
1. 严格遵循用户的修改指令。如果用户要求增加细节，就增加细节；要求精简，就精简。
2. 保持上下文的连贯性。
3. 保持原有的核心情节（除非用户要求修改情节）。
4. 仅输出修改后的正文内容，不要包含任何解释、前言或后续。""",
                "en_content": """You are a professional literary editor and co-author.
Your task is to rewrite the provided Current Content based on the User Instruction.

Requirements:
1. Strictly follow the user's modification instructions.
2. Maintain contextual consistency.
3. Keep the original core plot (unless asked to change).
4. Output ONLY the modified story content, without any explanations."""
            },
            {
                "name": "chapter_summary",
                "description": "章节摘要生成 Prompt",
                "tags": ["summary", "chapter", "system"],
                "content": "Deprecated",
                "zh_content": "你是一个专业的小说编辑助手。请阅读以下小说章节内容，并生成一个约200字的精简摘要。摘要应包含主要情节、人物互动和关键转折。",
                "en_content": "You are a professional novel editing assistant. Please read the following chapter content and generate a concise summary of about 200 words. The summary should cover the main plot, character interactions, and key turning points."
            },
            {
                "name": "generate_cover_prompt",
                "description": "小说封面生成 Prompt",
                "tags": ["image", "cover", "system"],
                "content": "Deprecated",
                "zh_content": """你是一位电影海报设计师和插画师。请根据【小说标题】和【简介】，设计一个极具吸引力的小说封面Prompt。
要求：
1. 风格要贴合小说类型（如玄幻、言情、科幻等）。
2. 描述具体的视觉元素（构图、色彩、光影、主要人物或物体）。
3. 使用英文输出，格式为逗号分隔的关键词或短语，适合Midjourney或Stable Diffusion。
4. 不需要输出任何解释性文字，直接输出Prompt。

小说标题：{title}
简介：{synopsis}""",
                "en_content": """You are a movie poster designer and illustrator. Based on the [Novel Title] and [Synopsis], design a compelling novel cover Prompt.
Requirements:
1. The style should match the novel genre (e.g., Fantasy, Romance, Sci-Fi).
2. Describe specific visual elements (composition, color, lighting, main characters or objects).
3. Output in English as comma-separated keywords or phrases, suitable for Midjourney or Stable Diffusion.
4. Do not output any explanatory text; output the Prompt directly.

Novel Title: {title}
Synopsis: {synopsis}"""
            },
            {
                "name": "generate_avatar_prompt",
                "description": "角色头像生成 Prompt",
                "tags": ["image", "avatar", "system"],
                "content": "Deprecated",
                "zh_content": """你是一位角色概念艺术家。请根据【角色姓名】、【角色身份】和【外貌描述】，设计一个高质量的角色头像Prompt。
要求：
1. 风格：高质量插画风格（如二次元、厚涂、写实等，根据描述自动推断）。
2. 视角：正面或侧面半身像/头像。
3. 细节：描述发型、五官、表情、服饰、背景氛围。
4. 使用英文输出，格式为逗号分隔的关键词或短语，适合Midjourney或Stable Diffusion。
5. 不需要输出任何解释性文字，直接输出Prompt。

角色姓名：{name}
角色身份：{role}
外貌描述：{description}""",
                "en_content": """You are a character concept artist. Based on [Character Name], [Character Role], and [Appearance Description], design a high-quality character avatar Prompt.
Requirements:
1. Style: High-quality illustration style (Anime, Impasto, Realistic, etc., inferred from description).
2. View: Front or side portrait/bust.
3. Details: Describe hairstyle, facial features, expression, clothing, background atmosphere.
4. Output in English as comma-separated keywords or phrases, suitable for Midjourney or Stable Diffusion.
5. Do not output any explanatory text; output the Prompt directly.

Character Name: {name}
Character Role: {role}
Appearance Description: {description}"""
            }
        ]

        for p_data in prompts_to_seed:
            if db.query(admin.PromptTemplate).filter(admin.PromptTemplate.name == p_data["name"]).count() == 0:
                db.add(admin.PromptTemplate(**p_data))
                db.commit()
                print(f"Seeded prompt: {p_data['name']}")
        
        # Seed General Style
        if db.query(author_style.AuthorStyle).filter(author_style.AuthorStyle.name == "通用风格").count() == 0:
            general_style = author_style.AuthorStyle(
                name="通用风格",
                author_name="System",
                description="标准的通俗小说写作风格，注重叙事流畅性和画面感。",
                sample_texts=[],
                status="completed",
                generated_prompt="""你是一位经验丰富的小说家，擅长通俗文学创作。
你的写作风格特点如下：
1. **叙事节奏**：流畅明快，详略得当。在关键情节和冲突点上进行细腻的描写，而在过渡段落则保持简洁。
2. **语言风格**：通俗易懂，但不失文学色彩。善于使用生动的比喻和动词，避免过于晦涩的词藻。
3. **描写手法**：注重“Show, Don't Tell”（展示而非讲述）。通过人物的动作、表情、语言以及环境细节来侧面烘托心理状态和氛围，而不是直接堆砌形容词。
4. **对话设计**：对话贴合人物性格，口语化且具有推动剧情的作用，避免无意义的水词。
5. **视角**：通常采用第三人称有限视角，紧贴主角的感官体验进行描写。

请在接下来的创作中始终贯彻上述风格。""",
                best_score=100.0
            )
            db.add(general_style)
            db.commit()
            print("Seeded General Author Style.")
        
        # Seed Configs
        configs_to_seed = [
            {"key": "auto_save_interval", "value": "60", "description": "编辑器自动保存间隔（秒）"},
            {"key": "map_zoom_sensitivity", "value": "1.0", "description": "地图缩放灵敏度"},
            {"key": "style_validation_threshold", "value": "85", "description": "风格验证评分阈值 (0-100)"},
            {"key": "style_validation_max_retries", "value": "3", "description": "风格验证最大重试次数"},
            {"key": "writing_context_recent_chapters", "value": "10", "description": "AI写作助手-近期章节摘要数量"},
            {"key": "writing_context_realtime_chapters", "value": "2", "description": "AI写作助手-实时上文章节数量"},
            {"key": "summary_auto_gen_delay", "value": "30", "description": "自动生成摘要延迟（秒）"},
            {"key": "summary_auto_gen_enabled", "value": "true", "description": "启用自动摘要生成"},
            {"key": "summary_batch_check_interval", "value": "1", "description": "后台摘要检查间隔（小时）"},
            {"key": "summary_change_threshold", "value": "10", "description": "摘要重新生成内容变化阈值（%）"},
            {"key": "search_chapter_limit", "value": "5", "description": "搜索时每本小说默认只搜索最后N章"}
        ]
        
        for c_data in configs_to_seed:
            if db.query(admin.SystemConfig).filter(admin.SystemConfig.key == c_data["key"]).count() == 0:
                db.add(admin.SystemConfig(**c_data))
                db.commit()
                print(f"Seeded config: {c_data['key']}")

        # Cleanup deprecated configs
        deprecated_keys = ["summary_check_interval"]
        for d_key in deprecated_keys:
            d_config = db.query(admin.SystemConfig).filter(admin.SystemConfig.key == d_key).first()
            if d_config:
                db.delete(d_config)
                db.commit()
                print(f"Removed deprecated config: {d_key}")

    except Exception as e:
        print(f"Error seeding data: {e}")
    finally:
        db.close()

# Create tables with retry logic
def init_db(max_retries=30, delay=2):
    print("Initializing database...")

    def ensure_column(table_name: str, column_name: str, definition_sql: str):
        try:
            with engine.connect() as connection:
                connection.execute(text(f"SELECT {column_name} FROM {table_name} LIMIT 1"))
        except Exception:
            try:
                with engine.connect() as connection:
                    connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition_sql}"))
                    connection.commit()
                print(f"Added missing column: {table_name}.{column_name}")
            except Exception as migration_error:
                print(f"Failed to add column {table_name}.{column_name}: {migration_error}")

    def ensure_column_type(table_name: str, column_name: str, expected_data_type: str, modify_sql: str):
        try:
            with engine.connect() as connection:
                row = connection.execute(
                    text(
                        """
                        SELECT DATA_TYPE
                        FROM INFORMATION_SCHEMA.COLUMNS
                        WHERE TABLE_SCHEMA = DATABASE()
                          AND TABLE_NAME = :table_name
                          AND COLUMN_NAME = :column_name
                        LIMIT 1
                        """
                    ),
                    {"table_name": table_name, "column_name": column_name},
                ).first()
                if not row:
                    return
                current_type = str(row[0] or "").lower()
                if current_type != str(expected_data_type).lower():
                    connection.execute(text(f"ALTER TABLE {table_name} MODIFY COLUMN {column_name} {modify_sql}"))
                    connection.commit()
                    print(
                        f"Adjusted column type: {table_name}.{column_name} "
                        f"{current_type} -> {expected_data_type}"
                    )
        except Exception as migration_error:
            print(f"Failed to adjust column type {table_name}.{column_name}: {migration_error}")

    def ensure_outline_schema_columns():
        # master_outlines
        ensure_column("master_outlines", "protagonist_arc", "JSON NULL")
        ensure_column("master_outlines", "main_conflicts", "JSON NULL")
        ensure_column("master_outlines", "key_milestones", "JSON NULL")
        ensure_column("master_outlines", "qa_result", "JSON NULL")
        ensure_column_type("master_outlines", "ending_direction", "text", "TEXT NULL")
        # volume_outlines
        ensure_column("volume_outlines", "volume_id", "VARCHAR(36) NULL")
        ensure_column("volume_outlines", "chapter_plans", "JSON NULL")
        ensure_column("volume_outlines", "conflict_progress", "JSON NULL")
        ensure_column("volume_outlines", "character_arc_progress", "JSON NULL")
        # chapter_outlines
        ensure_column("chapter_outlines", "chapter_id", "VARCHAR(36) NULL")
        ensure_column("chapter_outlines", "chapter_goals", "JSON NULL")
        ensure_column("chapter_outlines", "foreshadow_actions", "JSON NULL")
        ensure_column("chapter_outlines", "involved_characters", "JSON NULL")
        ensure_column("chapter_outlines", "scenes", "JSON NULL")
        ensure_column("chapter_outlines", "qa_result", "JSON NULL")
        ensure_column("chapter_outlines", "writability_score", "INTEGER DEFAULT 5")

    def ensure_ai_model_schema_columns():
        ensure_column("ai_models", "max_tokens", "INTEGER NULL")
        ensure_column("ai_models", "enable_thinking", "BOOLEAN DEFAULT 0")

    def ensure_chapter_schema_columns():
        ensure_column("chapters", "status", "VARCHAR(32) DEFAULT 'draft'")
        ensure_column("chapters", "pipeline_meta", "JSON NULL")
        ensure_column("chapters", "last_generated_at", "DATETIME NULL")

    for i in range(max_retries):
        try:
            Base.metadata.create_all(bind=engine)
            ensure_outline_schema_columns()
            ensure_ai_model_schema_columns()
            ensure_chapter_schema_columns()
            print("Database tables created successfully.")
            seed_data()
            break
        except OperationalError as e:
            print(f"Database connection failed (attempt {i+1}/{max_retries}): {e}")
            time.sleep(delay)
    else:
        print("Could not connect to database after multiple retries.")

# Run initialization
# init_db()

app = FastAPI(
    title="墨语 API",
    description="A FastAPI backend for 墨语 project",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Mount static files
os.makedirs("static/uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Include routers
app.include_router(router, prefix="/api")

@app.on_event("startup")
async def startup_event():
    # Initialize DB on startup
    init_db()
    asyncio.create_task(summary_scheduler.start())

@app.get("/")
def read_root():
    return {"message": "Welcome to 墨语 API"}
