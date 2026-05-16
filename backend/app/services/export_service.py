from typing import List, Optional, Union
from sqlalchemy.orm import Session
from ..models.novel import Novel as NovelModel
from ..models.volume import Volume as VolumeModel
from ..models.chapter import Chapter as ChapterModel
import io
import zipfile

class ExportService:
    def export_novel(self, db: Session, novel_id: str) -> Union[bytes, str]:
        novel = db.query(NovelModel).filter(NovelModel.id == novel_id).first()
        if not novel:
            return None
        
        # Create ZIP in memory
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            # Add synopsis
            info_content = f"书名：{novel.title}\n简介：{novel.synopsis or '无'}"
            zip_file.writestr(f"{novel.title}/简介.txt", info_content)

            # Load volumes with chapters
            volumes = db.query(VolumeModel).filter(VolumeModel.novel_id == novel_id).order_by(VolumeModel.order).all()
            
            for volume in volumes:
                volume_path = f"{novel.title}/{volume.title}"
                # Create volume folder (by adding a file inside or just path in file names)
                # ZipFile doesn't strictly need explicit folder creation, paths in filenames work.
                
                chapters = db.query(ChapterModel).filter(ChapterModel.volume_id == volume.id).order_by(ChapterModel.order).all()
                for chapter in chapters:
                    chapter_filename = f"{volume_path}/{chapter.title}.txt"
                    content = f"{chapter.title}\n\n{chapter.content or ''}"
                    zip_file.writestr(chapter_filename, content)
        
        return zip_buffer.getvalue()

    def export_volumes(self, db: Session, volume_ids: List[str]) -> Union[bytes, str]:
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            volumes = db.query(VolumeModel).filter(VolumeModel.id.in_(volume_ids)).all()
            volumes.sort(key=lambda x: x.order)
            
            for volume in volumes:
                chapters = db.query(ChapterModel).filter(ChapterModel.volume_id == volume.id).order_by(ChapterModel.order).all()
                for chapter in chapters:
                    chapter_filename = f"{volume.title}/{chapter.title}.txt"
                    content = f"{chapter.title}\n\n{chapter.content or ''}"
                    zip_file.writestr(chapter_filename, content)
        
        return zip_buffer.getvalue()

    def export_chapters(self, db: Session, chapter_ids: List[str]) -> str:
        # Keep chapters as single TXT for now? Or ZIP if multiple?
        # User requirement said "Each chapter should be independent txt file" implying ZIP for collections.
        # But specifically mentioned "Export Novel and Export Volume should be ZIP".
        # For "Export Chapters" (multi-select), it also makes sense to be ZIP if multiple selected.
        # But if user selects 1 chapter, maybe TXT?
        # Let's stick to TXT concatenation for chapters unless requested otherwise, 
        # BUT the prompt says "Export entire book and export volume should be in zip format".
        # It doesn't explicitly force Chapter export to be ZIP, but usually multi-chapter export implies it.
        # However, to be safe and strictly follow "Export Novel and Export Volume should be ZIP",
        # I will keep Chapter export as is (concatenated TXT) OR upgrade it if "Export Chapters" falls under general "Export" umbrella.
        # Re-reading: "Export entire book and export volume...".
        # Let's keep Chapter export simple (concatenated) for now as it wasn't explicitly demanded to change,
        # OR better: if multiple chapters, ZIP is cleaner.
        # Let's stick to the prompt: "Export Novel and Export Volume should be zip".
        
        chapters = db.query(ChapterModel).filter(ChapterModel.id.in_(chapter_ids)).all()
        
        def get_sort_key(chapter):
            return (chapter.volume.order, chapter.order)
            
        chapters.sort(key=get_sort_key)
        
        # If we want to support ZIP for chapters too, we can easily add it.
        # But for now let's leave it as text concatenation to match exact instruction scope unless ambiguous.
        # "Export entire book and export volume should be zip... each chapter should be independent txt".
        # This implies structure.
        
        content = ""
        for chapter in chapters:
            content += f"\n{chapter.title}\n"
            content += f"{chapter.content or ''}\n"
            
        return content

export_service = ExportService()
