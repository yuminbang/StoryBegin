from sqlalchemy.orm import Session
from app.models.author_style import AuthorStyle, AnalysisStatus
from app.models.admin import PromptTemplate, SystemConfig
from app.schemas.author_style import AuthorStyleCreate
from app.services.llm_service import llm_service
import json
import logging
import asyncio

logger = logging.getLogger(__name__)

class AuthorStyleService:
    def get_styles(self, db: Session, user_id: str, skip: int = 0, limit: int = 100):
        return db.query(AuthorStyle).filter(AuthorStyle.user_id == user_id).offset(skip).limit(limit).all()

    def get_style(self, db: Session, style_id: str, user_id: str = None):
        query = db.query(AuthorStyle).filter(AuthorStyle.id == style_id)
        if user_id:
            query = query.filter(AuthorStyle.user_id == user_id)
        return query.first()

    def create_style(self, db: Session, user_id: str, style: AuthorStyleCreate):
        db_style = AuthorStyle(
            name=style.name,
            author_name=style.author_name,
            description=style.description,
            sample_texts=style.sample_texts,
            test_samples=style.test_samples,
            status=AnalysisStatus.PENDING,
            user_id=user_id
        )
        db.add(db_style)
        db.commit()
        db.refresh(db_style)
        return db_style

    def delete_style(self, db: Session, style_id: str, user_id: str):
        db_style = db.query(AuthorStyle).filter(AuthorStyle.id == style_id, AuthorStyle.user_id == user_id).first()
        if db_style:
            db.delete(db_style)
            db.commit()
            return True
        return False

    def _get_prompt_content(self, db: Session, prompt_name: str, default_content: str) -> str:
        prompt_template = db.query(PromptTemplate).filter(PromptTemplate.name == prompt_name).first()
        if prompt_template:
            if prompt_template.active_language == "en":
                return prompt_template.en_content or prompt_template.content or prompt_template.zh_content
            else:
                return prompt_template.zh_content or prompt_template.content or prompt_template.en_content
        return default_content

    async def analyze_text_samples(self, samples: list[str], db: Session, user_id: str) -> dict:
        combined_text = "\n\n".join(samples)
        default_prompt = """You are an expert literary analyst. Your task is to analyze the provided text samples and extract a comprehensive "Author Style Fingerprint". Please return JSON."""
        system_prompt = self._get_prompt_content(db, "style_analysis_prompt", default_prompt)
        
        content = await llm_service.generate_response(
            user_input=combined_text,
            system_prompt=system_prompt,
            db=db,
            user_id=user_id
        )
        
        # Simple cleanup to ensure JSON
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
            
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            logger.error(f"Failed to decode JSON from LLM response: {content}")
            return {"raw_analysis": content}

    async def generate_style_prompt(self, features: dict, db: Session, user_id: str) -> str:
        features_str = json.dumps(features, ensure_ascii=False, indent=2)
        default_prompt = """You are a prompt engineer. Create a system prompt to guide an LLM to imitate this style."""
        system_prompt = self._get_prompt_content(db, "prompt_generation_prompt", default_prompt)
        
        return await llm_service.generate_response(
            user_input=features_str,
            system_prompt=system_prompt,
            db=db,
            user_id=user_id
        )

    async def extract_plot_from_sample(self, sample_text: str, db: Session, user_id: str) -> str:
        default_prompt = """Extract plot, characters, and setting from the text. Return JSON."""
        system_prompt = self._get_prompt_content(db, "style_plot_extraction_prompt", default_prompt)
        
        return await llm_service.generate_response(
            user_input=sample_text,
            system_prompt=system_prompt,
            db=db,
            user_id=user_id
        )

    async def verify_style(self, original_text: str, generated_text: str, db: Session, user_id: str) -> dict:
        default_prompt = """Compare the style of the two texts. Return JSON with 'similarity_score' (0-100), 'critique', and 'suggestions'."""
        system_prompt = self._get_prompt_content(db, "style_verification_prompt", default_prompt)
        
        user_input = f"Original Text:\n{original_text}\n\nGenerated Text:\n{generated_text}"
        
        content = await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=user_id
        )
        
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
            
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            logger.error(f"Failed to decode JSON from verification response: {content}")
            return {"similarity_score": 0, "critique": "Failed to parse", "suggestions": "None"}

    async def optimize_style_prompt(self, current_prompt: str, critique: str, suggestions: str, db: Session, user_id: str) -> str:
        default_prompt = """Optimize the system prompt based on the critique. Return only the new prompt."""
        system_prompt = self._get_prompt_content(db, "style_optimization_prompt", default_prompt)
        
        user_input = f"Current Prompt:\n{current_prompt}\n\nCritique:\n{critique}\n\nSuggestions:\n{suggestions}"
        
        return await llm_service.generate_response(
            user_input=user_input,
            system_prompt=system_prompt,
            db=db,
            user_id=user_id
        )

    async def process_style_analysis_task(self, style_id: str, db: Session):
        try:
            style = self.get_style(db, style_id)
            if not style:
                return
            
            user_id = style.user_id  # Get user_id from style

            style.status = AnalysisStatus.ANALYZING
            db.commit()

            # Step 1: Analyze Creation Samples
            features = await self.analyze_text_samples(style.sample_texts, db, user_id)
            style.style_features = features
            db.commit()

            # Step 2: Generate Initial Prompt
            style.status = AnalysisStatus.GENERATING
            db.commit()
            
            current_prompt = await self.generate_style_prompt(features, db, user_id)
            style.generated_prompt = current_prompt
            db.commit()

            # Check if validation is needed
            if not style.test_samples or len(style.test_samples) == 0:
                style.status = AnalysisStatus.COMPLETED
                db.commit()
                return

            # Validation Loop
            test_sample = style.test_samples[0] # Use the first test sample for now
            
            # Get Configs
            threshold_config = db.query(SystemConfig).filter(SystemConfig.key == "style_validation_threshold").first()
            max_retries_config = db.query(SystemConfig).filter(SystemConfig.key == "style_validation_max_retries").first()
            
            threshold = float(threshold_config.value) if threshold_config else 85.0
            max_retries = int(max_retries_config.value) if max_retries_config else 3
            
            best_score = 0.0
            best_prompt = current_prompt
            best_validation_text = ""
            optimization_log = []
            
            # Extract plot once
            plot_info_json = await self.extract_plot_from_sample(test_sample, db, user_id)
            
            for i in range(max_retries + 1):
                # Update Status
                if i == 0:
                    style.status = AnalysisStatus.VALIDATING
                else:
                    style.status = f"{AnalysisStatus.OPTIMIZING}: Round {i}"
                db.commit()

                # Generate new content
                gen_user_input = f"Please rewrite the following story plot using the target author's style:\n{plot_info_json}"
                
                generated_text = await llm_service.generate_response(
                    user_input=gen_user_input,
                    system_prompt=current_prompt,
                    db=db,
                    user_id=user_id
                )
                
                # Verify
                verification_result = await self.verify_style(test_sample, generated_text, db, user_id)
                score = verification_result.get("similarity_score", 0)
                
                log_entry = {
                    "iteration": i,
                    "score": score,
                    "critique": verification_result.get("critique"),
                    "suggestions": verification_result.get("suggestions"),
                    "prompt_snapshot": current_prompt
                }
                optimization_log.append(log_entry)
                
                if score > best_score:
                    best_score = score
                    best_prompt = current_prompt
                    best_validation_text = generated_text
                
                # Update DB progressively
                style.iteration_count = i + 1
                style.best_score = best_score
                style.optimization_log = optimization_log
                db.commit()
                
                if score >= threshold:
                    break
                
                if i < max_retries:
                    # Optimize prompt for next round
                    current_prompt = await self.optimize_style_prompt(
                        current_prompt, 
                        verification_result.get("critique"), 
                        verification_result.get("suggestions"), 
                        db,
                        user_id
                    )

            # Save best result
            style.generated_prompt = best_prompt
            style.validation_text = best_validation_text
            style.status = AnalysisStatus.COMPLETED
            db.commit()

        except Exception as e:
            logger.error(f"Error processing style analysis for {style_id}: {str(e)}")
            style = self.get_style(db, style_id) # Re-fetch to be safe
            if style:
                style.status = AnalysisStatus.FAILED
                db.commit()

author_style_service = AuthorStyleService()
