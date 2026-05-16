from typing import List, Optional
from ..schemas.chapter import ChapterCreate, ChapterUpdate
from ..models.chapter import Chapter as ChapterModel
from ..models.volume import Volume as VolumeModel
from ..models.novel import Novel as NovelModel
from ..models.daily_statistic import DailyStatistic
from sqlalchemy.orm import Session
from datetime import date

class ChapterService:
    def _update_daily_statistic(self, db: Session, novel_id: str, word_count_delta: int):
        if word_count_delta == 0:
            return
            
        today = date.today()
        stat = db.query(DailyStatistic).filter(
            DailyStatistic.novel_id == novel_id,
            DailyStatistic.date == today
        ).first()
        
        if stat:
            stat.word_count += word_count_delta
        else:
            stat = DailyStatistic(
                novel_id=novel_id,
                date=today,
                word_count=word_count_delta
            )
            db.add(stat)

    def create_chapter(self, db: Session, chapter: ChapterCreate) -> ChapterModel:
        # Check volume exists
        volume = db.query(VolumeModel).filter(VolumeModel.id == chapter.volume_id).first()
        if not volume:
            raise ValueError("Volume not found")

        # Calculate order
        last_chapter = db.query(ChapterModel).filter(ChapterModel.volume_id == chapter.volume_id).order_by(ChapterModel.order.desc()).first()
        new_order = (last_chapter.order + 1) if last_chapter else 1

        if chapter.order and chapter.order > 0:
            new_order = chapter.order

        db_chapter = ChapterModel(
            volume_id=chapter.volume_id,
            title=chapter.title,
            content=chapter.content or "",
            word_count=len(chapter.content) if chapter.content else 0,
            order=new_order
        )
        db.add(db_chapter)
        
        # Update Novel stats
        novel = db.query(NovelModel).filter(NovelModel.id == volume.novel_id).first()
        if novel:
            novel.current_chapters += 1
            novel.current_words += db_chapter.word_count
            
            # Update daily statistics
            self._update_daily_statistic(db, novel.id, db_chapter.word_count)
            
            # Check and update status based on word count
            if novel.expected_word_count > 0:
                if novel.current_words >= novel.expected_word_count:
                    if novel.status == "连载中":
                        novel.status = "已完结"
                else:
                    if novel.status == "已完结":
                        novel.status = "连载中"
        
        db.commit()
        db.refresh(db_chapter)
        return db_chapter

    def get_chapter(self, db: Session, chapter_id: str) -> Optional[ChapterModel]:
        return db.query(ChapterModel).filter(ChapterModel.id == chapter_id).first()

    def get_chapters_by_volume_id(self, db: Session, volume_id: str) -> List[ChapterModel]:
        return db.query(ChapterModel).filter(ChapterModel.volume_id == volume_id).order_by(ChapterModel.order).all()

    def get_recent_chapters(self, db: Session, limit: int = 3):
        results = db.query(
            ChapterModel.id,
            ChapterModel.title,
            ChapterModel.updated_at,
            NovelModel.title.label("novel_title")
        ).join(
            VolumeModel, ChapterModel.volume_id == VolumeModel.id
        ).join(
            NovelModel, VolumeModel.novel_id == NovelModel.id
        ).order_by(
            ChapterModel.updated_at.desc()
        ).limit(limit).all()
        return results

    def get_previous_chapters(self, db: Session, chapter_id: str, limit: int = 20) -> List[ChapterModel]:
        """
        Get the list of chapters preceding the given chapter_id, ordered by proximity (closest first).
        Returns up to 'limit' chapters.
        """
        current_chapter = self.get_chapter(db, chapter_id)
        if not current_chapter:
            return []
        
        current_volume = db.query(VolumeModel).filter(VolumeModel.id == current_chapter.volume_id).first()
        if not current_volume:
            return []

        # Get all volumes for the novel, ordered
        volumes = db.query(VolumeModel).filter(VolumeModel.novel_id == current_volume.novel_id).order_by(VolumeModel.order).all()
        
        previous_chapters = []
        
        # Find index of current volume
        try:
            current_vol_idx = next(i for i, v in enumerate(volumes) if v.id == current_volume.id)
        except StopIteration:
            return []

        # Iterate volumes backwards from current
        for i in range(current_vol_idx, -1, -1):
            vol = volumes[i]
            # Get chapters for this volume, ordered desc (latest first)
            chapters = db.query(ChapterModel).filter(ChapterModel.volume_id == vol.id).order_by(ChapterModel.order.desc()).all()
            
            for ch in chapters:
                # If in current volume, skip chapters after (and including) current
                if vol.id == current_volume.id:
                    if ch.order >= current_chapter.order:
                        continue
                
                previous_chapters.append(ch)
                if len(previous_chapters) >= limit:
                    return previous_chapters
                    
        return previous_chapters

    def update_chapter(self, db: Session, chapter_id: str, chapter: ChapterUpdate) -> Optional[ChapterModel]:
        # 使用 with_for_update 锁定行，防止并发更新覆盖
        db_chapter = db.query(ChapterModel).filter(ChapterModel.id == chapter_id).with_for_update().first()
        if not db_chapter:
            return None

        old_word_count = db_chapter.word_count
        
        # 记录是否需要更新字数统计
        word_count_changed = False
        delta = 0

        if chapter.title is not None:
            db_chapter.title = chapter.title
        if chapter.content is not None:
            db_chapter.content = chapter.content
            new_word_count = len(chapter.content)
            delta = new_word_count - old_word_count
            db_chapter.word_count = new_word_count
            word_count_changed = True
        if chapter.order is not None:
            db_chapter.order = chapter.order

        # Update Novel stats if word count changed
        if word_count_changed and delta != 0:
            volume = db.query(VolumeModel).filter(VolumeModel.id == db_chapter.volume_id).first()
            if volume:
                # 同样锁定 Novel 行，确保原子更新总字数
                novel = db.query(NovelModel).filter(NovelModel.id == volume.novel_id).with_for_update().first()
                if novel:
                    novel.current_words += delta
                    
                    # Update daily statistics
                    self._update_daily_statistic(db, novel.id, delta)
                    
                    # Check and update status based on word count
                    if novel.expected_word_count > 0:
                        if novel.current_words >= novel.expected_word_count:
                            if novel.status == "连载中":
                                novel.status = "已完结"
                        else:
                            if novel.status == "已完结":
                                novel.status = "连载中"

        db.commit()
        db.refresh(db_chapter)
        return db_chapter

    def delete_chapter(self, db: Session, chapter_id: str) -> bool:
        db_chapter = db.query(ChapterModel).filter(ChapterModel.id == chapter_id).first()
        if not db_chapter:
            return False
        
        volume = db.query(VolumeModel).filter(VolumeModel.id == db_chapter.volume_id).first()
        if volume:
            novel = db.query(NovelModel).filter(NovelModel.id == volume.novel_id).first()
            if novel:
                print(f"Deleting chapter {chapter_id}. Before: {novel.current_chapters} chapters, {novel.current_words} words.")
                novel.current_chapters -= 1
                novel.current_words -= db_chapter.word_count
                print(f"After: {novel.current_chapters} chapters, {novel.current_words} words.")
                
                # Update daily statistics
                self._update_daily_statistic(db, novel.id, -db_chapter.word_count)
                
                # Check and update status based on word count
                if novel.expected_word_count > 0:
                    if novel.current_words >= novel.expected_word_count:
                        if novel.status == "连载中":
                            novel.status = "已完结"
                    else:
                        if novel.status == "已完结":
                            novel.status = "连载中"

        db.delete(db_chapter)
        db.commit()
        return True

chapter_service = ChapterService()
