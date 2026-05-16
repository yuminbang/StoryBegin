from typing import List, Optional
from ..schemas.novel import Novel as NovelSchema
from ..models.novel import Novel as NovelModel
from sqlalchemy.orm import Session
import uuid
from datetime import datetime
import os
import shutil
from fastapi import UploadFile

class NovelService:
    def __init__(self):
        self.upload_dir = "static/uploads"
        os.makedirs(self.upload_dir, exist_ok=True)

    def save_cover_image(self, file: UploadFile) -> str:
        if not file:
            return None
        
        file_extension = os.path.splitext(file.filename)[1]
        filename = f"{uuid.uuid4()}{file_extension}"
        file_path = os.path.join(self.upload_dir, filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        return f"/static/uploads/{filename}"

    def create_novel(self, db: Session, title: str, synopsis: str, expected_word_count: int, genres: List[str], user_id: str, status: str = "连载中", cover_image: UploadFile = None) -> NovelSchema:
        cover_image_path = None
        if cover_image:
            cover_image_path = self.save_cover_image(cover_image)

        db_novel = NovelModel(
            title=title,
            synopsis=synopsis,
            expected_word_count=expected_word_count,
            genres=genres,
            cover_image=cover_image_path,
            status=status,
            current_words=0,
            current_chapters=0,
            user_id=user_id
        )
        db.add(db_novel)
        db.commit()
        db.refresh(db_novel)
        return db_novel

    def get_novels(self, db: Session, user_id: str) -> List[NovelSchema]:
        return db.query(NovelModel).filter(NovelModel.user_id == user_id).order_by(NovelModel.updated_at.desc()).all()

    def get_novel(self, db: Session, novel_id: str, user_id: str) -> Optional[NovelSchema]:
        return db.query(NovelModel).filter(NovelModel.id == novel_id, NovelModel.user_id == user_id).first()

    def get_novel_by_id_only(self, db: Session, novel_id: str) -> Optional[NovelSchema]:
        return db.query(NovelModel).filter(NovelModel.id == novel_id).first()

    def update_novel(
        self, 
        db: Session, 
        novel_id: str,
        user_id: str, 
        title: str = None, 
        synopsis: str = None, 
        expected_word_count: int = None, 
        status: str = None,
        genres: List[str] = None, 
        cover_image: UploadFile = None
    ) -> Optional[NovelSchema]:
        db_novel = db.query(NovelModel).filter(NovelModel.id == novel_id, NovelModel.user_id == user_id).first()
        if not db_novel:
            return None

        if title:
            db_novel.title = title
        if synopsis:
            db_novel.synopsis = synopsis
        if expected_word_count is not None:
            db_novel.expected_word_count = expected_word_count
        if status:
            db_novel.status = status
        if genres is not None:
            db_novel.genres = genres
        
        # Auto-complete logic
        if db_novel.expected_word_count > 0:
            if db_novel.current_words >= db_novel.expected_word_count:
                # If progress is 100% and status is "Serializing", update to "Completed"
                if db_novel.status == "连载中":
                    db_novel.status = "已完结"
            else:
                # If progress < 100% and status is "Completed", revert to "Serializing"
                if db_novel.status == "已完结":
                    db_novel.status = "连载中"

        if cover_image:
            cover_image_path = self.save_cover_image(cover_image)
            db_novel.cover_image = cover_image_path

        db.commit()
        db.refresh(db_novel)
        return db_novel

    def delete_novel(self, db: Session, novel_id: str, user_id: str) -> bool:
        db_novel = db.query(NovelModel).filter(NovelModel.id == novel_id, NovelModel.user_id == user_id).first()
        if not db_novel:
            return False
        
        # Due to cascade="all, delete-orphan" in NovelModel, 
        # deleting the novel will automatically delete volumes, chapters, etc.
        db.delete(db_novel)
        db.commit()
        return True

    def update_outline(self, db: Session, novel_id: str, user_id: str, outline: dict) -> Optional[NovelSchema]:
        db_novel = db.query(NovelModel).filter(NovelModel.id == novel_id, NovelModel.user_id == user_id).first()
        if not db_novel:
            return None
        
        # Merge with existing outline to preserve missing fields
        current_outline = db_novel.outline or {}
        if isinstance(current_outline, dict):
            # If new outline is missing keys that exist in current_outline, keep them
            for key in ["text", "structure", "nodes", "edges"]:
                if key in current_outline and (key not in outline or outline[key] is None):
                    outline[key] = current_outline[key]
        
        db_novel.outline = outline
        db.commit()
        db.refresh(db_novel)
        return db_novel

novel_service = NovelService()
