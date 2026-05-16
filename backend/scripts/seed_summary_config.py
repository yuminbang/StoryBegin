import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.core.database import SessionLocal
from app.models.admin import PromptTemplate, SystemConfig

def seed_data():
    db = SessionLocal()
    try:
        # 1. Seed Prompt
        prompt_name = "chapter_summary"
        prompt_content = "你是一个专业的小说编辑助手。请阅读以下小说章节内容，并生成一个约200字的精简摘要。摘要应包含主要情节、人物互动和关键转折。"
        
        existing_prompt = db.query(PromptTemplate).filter(PromptTemplate.name == prompt_name).first()
        if not existing_prompt:
            print(f"Creating prompt '{prompt_name}'...")
            new_prompt = PromptTemplate(
                name=prompt_name,
                content=prompt_content, # Fallback for legacy column
                zh_content=prompt_content,
                active_language="zh",
                description="Prompt for generating chapter summaries",
                tags=["summary", "chapter"]
            )
            db.add(new_prompt)
        else:
            print(f"Prompt '{prompt_name}' already exists.")

        # 2. Seed System Configs
        configs = [
            {"key": "summary_auto_gen_delay", "value": "30", "description": "自动生成摘要延迟（秒）"},
            {"key": "summary_change_threshold", "value": "10", "description": "摘要重新生成内容变化阈值（%）"},
            {"key": "summary_auto_gen_enabled", "value": "true", "description": "启用自动摘要生成"},
            {"key": "summary_batch_check_interval", "value": "1", "description": "后台摘要检查间隔（小时）"},
            {"key": "search_chapter_limit", "value": "5", "description": "搜索时每本小说默认只搜索最后N章"}
        ]

        for config in configs:
            existing_config = db.query(SystemConfig).filter(SystemConfig.key == config["key"]).first()
            if not existing_config:
                print(f"Creating config '{config['key']}'...")
                new_config = SystemConfig(
                    key=config["key"],
                    value=config["value"],
                    description=config["description"]
                )
                db.add(new_config)
            else:
                print(f"Config '{config['key']}' already exists.")

        db.commit()
        print("Seeding completed successfully.")

    except Exception as e:
        print(f"Error seeding data: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_data()
