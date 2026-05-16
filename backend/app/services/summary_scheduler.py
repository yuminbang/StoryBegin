import asyncio
import logging
import hashlib
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.chapter import Chapter
from app.models.admin import SystemConfig, PromptTemplate
from app.services.llm_service import llm_service
from app.services.prompt_service import prompt_service

logger = logging.getLogger(__name__)

class SummaryScheduler:
    def __init__(self):
        self.is_running = False

    async def start(self):
        self.is_running = True
        logger.info("Starting SummaryScheduler...")
        while self.is_running:
            try:
                await self.run_check()
            except Exception as e:
                logger.error(f"Error in SummaryScheduler: {e}")
            
            # Wait before next iteration
            # We fetch interval from DB every time to allow dynamic updates
            interval_hours = 1
            try:
                with SessionLocal() as db:
                    config = db.query(SystemConfig).filter(SystemConfig.key == "summary_batch_check_interval").first()
                    if config and config.value.isdigit():
                        interval_hours = int(config.value)
            except Exception:
                pass
            
            # Convert hours to seconds
            interval_seconds = interval_hours * 3600
            
            logger.info(f"SummaryScheduler sleeping for {interval_seconds} seconds ({interval_hours} hours).")
            await asyncio.sleep(interval_seconds)

    async def run_check(self):
        logger.info("Running summary check...")
        with SessionLocal() as db:
            # 1. Check if enabled
            enabled_config = db.query(SystemConfig).filter(SystemConfig.key == "summary_auto_gen_enabled").first()
            if enabled_config and enabled_config.value.lower() != 'true':
                logger.info("Summary auto-generation is disabled.")
                return

            # 2. Get prompt
            system_prompt = "你是一个专业的小说编辑助手。请阅读以下小说章节内容，并生成一个约200字的精简摘要。摘要应包含主要情节、人物互动和关键转折。"
            db_prompt = prompt_service.get_prompt_by_name(db, "chapter_summary")
            if db_prompt:
                if db_prompt.active_language == "en" and db_prompt.en_content:
                    system_prompt = db_prompt.en_content
                elif db_prompt.zh_content:
                    system_prompt = db_prompt.zh_content
                elif db_prompt.content:
                    system_prompt = db_prompt.content

            # 3. Find chapters needing summary
            # We fetch all chapters (naive approach, optimize with pagination if needed)
            # In a real large app, we'd add a 'needs_summary' flag or 'last_checked' timestamp.
            chapters = db.query(Chapter).all()
            
            count = 0
            for chapter in chapters:
                if not chapter.content:
                    continue
                
                # Check 1: Missing summary
                needs_gen = not chapter.summary
                
                # Check 2: Outdated summary
                if not needs_gen:
                    current_hash = hashlib.sha256(chapter.content.encode('utf-8')).hexdigest()
                    if current_hash != chapter.content_hash:
                        needs_gen = True
                
                if needs_gen:
                    logger.info(f"Generating summary for chapter {chapter.id} ({chapter.title})...")
                    try:
                        # Get user_id for model configuration
                        user_id = None
                        if chapter.volume and chapter.volume.novel:
                            user_id = chapter.volume.novel.user_id

                        summary = await llm_service.generate_response(
                            user_input=chapter.content,
                            system_prompt=system_prompt,
                            db=db,
                            user_id=user_id
                        )
                        
                        chapter.summary = summary
                        chapter.content_hash = hashlib.sha256(chapter.content.encode('utf-8')).hexdigest()
                        db.add(chapter)
                        db.commit()
                        count += 1
                        
                        # Rate limit: sleep a bit between generations to avoid hitting rate limits
                        await asyncio.sleep(5) 
                        
                    except Exception as e:
                        logger.error(f"Failed to generate summary for chapter {chapter.id}: {e}")
            
            logger.info(f"Batch summary generation completed. Processed {count} chapters.")

summary_scheduler = SummaryScheduler()
