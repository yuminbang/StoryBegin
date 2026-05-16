from openai import AsyncOpenAI
from app.models.admin import AIModel
from sqlalchemy.orm import Session
import logging
import uuid
import os
import httpx

logger = logging.getLogger(__name__)

class ImageService:
    async def generate_image(self, prompt: str, db: Session, user_id: str = None) -> str:
        # Find active image model
        query = db.query(AIModel).filter(
            AIModel.is_active == True, 
            AIModel.category == 'image'
        )
        
        if user_id:
            query = query.filter(AIModel.user_id == user_id)
            
        model = query.first()
        
        if not model:
            raise ValueError("No active image generation model configured.")
            
        client = AsyncOpenAI(
            api_key=model.api_key,
            base_url=model.base_url
        )
        
        try:
            logger.info(f"Generating image with model: {model.name}")
            logger.info(f"Image Prompt: {prompt}")
            response = await client.images.generate(
                model=model.name,
                prompt=prompt,
                n=1,
                size="1024x1024"
            )
            image_url = response.data[0].url
            
            # Download and save locally
            async with httpx.AsyncClient() as http_client:
                r = await http_client.get(image_url)
                r.raise_for_status()
                
                filename = f"generated_{uuid.uuid4()}.png"
                # Assume static/uploads exists (created in main.py)
                save_path = os.path.join("static", "uploads", filename)
                
                with open(save_path, "wb") as f:
                    f.write(r.content)
            
            # Return local URL (assuming /static mount)
            return f"/static/uploads/{filename}"
            
        except Exception as e:
            logger.error(f"Image generation failed: {e}")
            raise e

    async def generate_novel_cover(self, title: str, synopsis: str, db: Session, user_id: str = None) -> str:
        from app.services.llm_service import llm_service
        from app.models.admin import PromptTemplate
        
        # 1. Get Prompt Template
        template = db.query(PromptTemplate).filter(PromptTemplate.name == "generate_cover_prompt").first()
        if not template:
            # Fallback - detailed prompt for web novel cover generation
            prompt_template = """你是一位专业的网络小说封面插画师。请根据以下小说信息，生成一个详细的中文AI绘图提示词。

小说信息：
- 标题：{title}
- 简介：{synopsis}

严格设计要求：
1. **必须**从简介中提取核心场景、主角形象或关键元素作为画面主体
2. 分析故事类型选择匹配的视觉风格（玄幻/仙侠/都市/言情/悬疑/历史等）
3. 画面构图要有视觉冲击力，适合网络小说平台展示
4. 色调和光影要与故事氛围一致
5. 输出用于生成插画的提示词，而不是书本的图片

输出格式：直接输出中文绘图提示词，例如：
"[从简介提取的主角或核心意象]，[场景细节]，[氛围光影]，[艺术风格]，精美数字插画"

严格禁止：
- 书本、书籍、书脊、封皮、立体书、放在桌上的书、手拿书本等任何书籍实体元素
- 任何文字、标题、水印、签名（画面中不要出现任何可读文字）
- 我要的是纯粹的封面插画，不是带文字的书籍照片"""
        else:
            prompt_template = template.content or template.zh_content

        # 2. Generate Image Prompt using Text Model
        full_prompt = prompt_template.format(title=title, synopsis=synopsis)
        logger.info(f"=== Novel Cover Generation ===")
        logger.info(f"Title: {title}")
        logger.info(f"Synopsis: {synopsis}")
        # logger.info(f"Full Prompt: {full_prompt[:200]}...")

        system_prompt = f"""你是一位专业的 AI 绘图提示词工程师。
你的任务是根据小说标题和简介生成详细的中文绘图提示词。

小说标题：{title}
小说简介：{synopsis}

要求：
1. 必须从简介中提取具体的场景、人物、元素
2. 提示词必须包含简介中的关键信息
3. 只输出绘图提示词，不要任何解释
4. 用中文输出"""
        
        try:
            image_prompt = await llm_service.generate_response(full_prompt, system_prompt=system_prompt, db=db, user_id=user_id)
            
            # 3. Clean and Validate Prompt
            image_prompt = image_prompt.strip().strip('"').strip("'")
            if image_prompt.lower().startswith("prompt:"):
                 image_prompt = image_prompt[7:].strip()
            
            # Check for invalid outputs (like "Deprecated" errors from LLM)
            if len(image_prompt) < 10 or "deprecated" in image_prompt.lower() or "error" in image_prompt.lower():
                 logger.warning(f"LLM generated invalid prompt: {image_prompt}. Falling back to basic prompt.")
                 # Fallback: extract theme from synopsis for meaningful cover
                 synopsis_theme = synopsis[:100] if len(synopsis) > 100 else synopsis
                 image_prompt = f"小说封面插画，故事主题：{synopsis_theme}，氛围感强，细节丰富，精美数字艺术，高质量"

            logger.info(f"=== Final Image Prompt ===")
            logger.info(f"Prompt length: {len(image_prompt)} chars")
            logger.info(f"Prompt content: {image_prompt}")
            
            # 4. Generate Image
            return await self.generate_image(image_prompt, db, user_id=user_id)
            
        except Exception as e:
            logger.error(f"Failed to generate cover workflow: {e}")
            raise e

image_service = ImageService()
