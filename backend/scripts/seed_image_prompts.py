import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import SessionLocal
from app.models.admin import PromptTemplate

def seed_image_prompts():
    db = SessionLocal()
    try:
        prompts = [
            {
                "name": "generate_cover_prompt",
                "content": """你是一位电影海报设计师和插画师。请根据【小说标题】和【简介】，设计一个极具吸引力的小说封面Prompt。

输入：
- 标题：{title}
- 简介：{synopsis}

Prompt编写指南：
1. **核心意象**：从简介中提取最具代表性的一个场景或符号作为视觉中心。
2. **氛围营造**：通过天气、光线、色彩对比来传达小说的基调（悬疑、浪漫、热血等）。
3. **构图美学**：Rule of thirds, Golden ratio, Cinematic composition.
4. **风格指定**：Digital art, Matte painting, Surrealism, etc.

请直接输出用于AI绘图的英文Prompt。""",
                "description": "Generate image prompt for novel cover",
                "tags": ["image", "cover", "novel"]
            },
            {
                "name": "generate_avatar_prompt",
                "content": """你是一位资深的角色概念设计师。请根据提供的角色档案，编写一段用于生成角色头像的详细英文Prompt。

输入信息：
- 姓名：{name}
- 身份：{role}
- 描述：{description}

Prompt编写要求：
1. **外貌细节**：详细描述眼睛、发型、肤色、面部特征。
2. **服饰与配饰**：符合角色身份的衣着细节。
3. **表情与神态**：体现角色性格的表情（冷酷、微笑、忧郁等）。
4. **艺术风格**：指定适合的画风（如 Anime style, Realistic photo, Concept art）。
5. **构图**：Headshot, Portrait, Front view, Looking at viewer.

请直接输出英文提示词，不要包含其他内容。""",
                "description": "Generate image prompt for character avatar",
                "tags": ["image", "avatar", "character"]
            }
        ]

        for p in prompts:
            existing = db.query(PromptTemplate).filter(PromptTemplate.name == p["name"]).first()
            if not existing:
                print(f"Creating prompt '{p['name']}'...")
                new_prompt = PromptTemplate(
                    name=p["name"],
                    content=p["content"],
                    zh_content=p["content"],
                    active_language="zh",
                    description=p["description"],
                    tags=p["tags"]
                )
                db.add(new_prompt)
            else:
                print(f"Prompt '{p['name']}' already exists.")

        db.commit()
        print("Image prompts seeded successfully.")

    except Exception as e:
        print(f"Error seeding image prompts: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_image_prompts()
