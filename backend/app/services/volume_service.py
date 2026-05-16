from typing import List, Optional
from ..schemas.volume import VolumeCreate, VolumeUpdate
from ..models.volume import Volume as VolumeModel
from ..models.chapter import Chapter as ChapterModel
from ..models.novel import Novel as NovelModel
from sqlalchemy.orm import Session
from datetime import date
from ..models.daily_statistic import DailyStatistic

class VolumeService:
    def create_volume(self, db: Session, volume: VolumeCreate) -> VolumeModel:
        # Calculate order
        last_volume = db.query(VolumeModel).filter(VolumeModel.novel_id == volume.novel_id).order_by(VolumeModel.order.desc()).first()
        new_order = (last_volume.order + 1) if last_volume else 1
        
        # If user provided order, use it (though usually frontend might not send it for creation)
        if volume.order and volume.order > 0:
             new_order = volume.order

        db_volume = VolumeModel(
            novel_id=volume.novel_id,
            title=volume.title,
            order=new_order
        )
        db.add(db_volume)
        db.commit()
        db.refresh(db_volume)
        return db_volume

    def get_volumes_by_novel_id(self, db: Session, novel_id: str) -> List[VolumeModel]:
        return db.query(VolumeModel).filter(VolumeModel.novel_id == novel_id).order_by(VolumeModel.order).all()

    def update_volume(self, db: Session, volume_id: str, volume: VolumeUpdate) -> Optional[VolumeModel]:
        db_volume = db.query(VolumeModel).filter(VolumeModel.id == volume_id).first()
        if not db_volume:
            return None

        if volume.title is not None:
            db_volume.title = volume.title
        if volume.order is not None:
            db_volume.order = volume.order

        db.commit()
        db.refresh(db_volume)
        return db_volume

    def delete_volume(self, db: Session, volume_id: str) -> bool:
        db_volume = db.query(VolumeModel).filter(VolumeModel.id == volume_id).first()
        if not db_volume:
            return False
        
        # Calculate stats to deduct
        chapters = db.query(ChapterModel).filter(ChapterModel.volume_id == volume_id).all()
        total_words = sum(c.word_count for c in chapters)
        total_chapters = len(chapters)
        
        novel = db.query(NovelModel).filter(NovelModel.id == db_volume.novel_id).first()
        if novel:
            novel.current_chapters = max(0, novel.current_chapters - total_chapters)
            novel.current_words = max(0, novel.current_words - total_words)
            
            # Update daily statistics (deduct from today for simplicity, or we could just leave it)
            # Actually deducting historical stats is complex. Let's just deduct from today if we want to track net change,
            # but usually deletion is a correction.
            # Let's deduct from today's statistic to keep chart consistent with current_words
            self._update_daily_statistic(db, novel.id, -total_words)
            
            # Check and update status based on word count
            if novel.expected_word_count > 0:
                if novel.current_words >= novel.expected_word_count:
                    if novel.status == "连载中":
                        novel.status = "已完结"
                else:
                    if novel.status == "已完结":
                        novel.status = "连载中"
        
        db.delete(db_volume)
        db.commit()
        return True

    def _update_daily_statistic(self, db: Session, novel_id: str, word_count_delta: int):
        if word_count_delta == 0:
            return

        today = date.today()
        daily_stat = db.query(DailyStatistic).filter(
            DailyStatistic.novel_id == novel_id,
            DailyStatistic.date == today
        ).first()

        if daily_stat:
            daily_stat.word_count += word_count_delta
            # Ensure not negative if it's just a daily delta tracker? 
            # Actually if we delete more than wrote today, it could be negative net change.
            # But usually we track "total words written today". Deletion shouldn't necessarily reduce "effort" unless it's correction.
            # However, to match `current_words` sum, we probably should reduce it.
        else:
            # If no stat for today, create one?
            # If we are deleting, and no stat today, creating a negative stat might look weird on chart (bar going down).
            # But it is mathematically correct for "Net Change".
            daily_stat = DailyStatistic(novel_id=novel_id, date=today, word_count=word_count_delta)
            db.add(daily_stat)

volume_service = VolumeService()
