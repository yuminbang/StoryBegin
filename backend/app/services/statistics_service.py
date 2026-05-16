from sqlalchemy.orm import Session
from sqlalchemy import func
from ..models.novel import Novel
from ..models.chapter import Chapter
from ..models.volume import Volume
from ..models.character import Character
from ..models.daily_statistic import DailyStatistic
from ..schemas.statistics import NovelStatistics, WritingCalendarData, WordCountTrendData, ChapterWordCountData, WordCloudData, NovelSummary, CharacterMentionData
from collections import Counter
import re
import os
import sys

# Add libs to path to support jieba
current_dir = os.path.dirname(os.path.abspath(__file__))
# app/services -> app -> backend (root)
backend_root = os.path.dirname(os.path.dirname(current_dir))
libs_path = os.path.join(backend_root, "libs")

if not os.path.exists(libs_path):
    # Fallback: Try looking in project root/backend/libs (original logic)
    project_root = os.path.dirname(backend_root)
    libs_path = os.path.join(project_root, "backend", "libs")

if libs_path not in sys.path:
    sys.path.insert(0, libs_path)

try:
    import jieba
except ImportError:
    jieba = None

from datetime import datetime, timedelta

class StatisticsService:
    def get_novel_statistics(self, db: Session, novel_id: str) -> NovelStatistics:
        novel = db.query(Novel).filter(Novel.id == novel_id).first()
        if not novel:
            return None
        
        # Check if migration is needed (if DailyStatistic is empty but Chapters exist)
        has_stats = db.query(DailyStatistic).filter(DailyStatistic.novel_id == novel_id).count() > 0
        has_chapters = db.query(Chapter).join(Volume).filter(Volume.novel_id == novel_id).count() > 0
        
        if has_chapters and not has_stats:
            # Migration: Populate DailyStatistic from Chapter.created_at
            chapters = db.query(Chapter).join(Volume).filter(Volume.novel_id == novel_id).all()
            stats_map = {}
            for chapter in chapters:
                if chapter.created_at:
                    date_val = chapter.created_at.date()
                    stats_map[date_val] = stats_map.get(date_val, 0) + chapter.word_count
            
            for date_val, count in stats_map.items():
                db.add(DailyStatistic(novel_id=novel_id, date=date_val, word_count=count))
            db.commit()

        # Query chapters via Volume
        chapters = db.query(Chapter).join(Volume).filter(Volume.novel_id == novel_id).order_by(Chapter.created_at).all()
        
        # 0. Summary
        total_words = sum(c.word_count for c in chapters)
        total_chapters = len(chapters)
        avg_length = int(total_words / total_chapters) if total_chapters > 0 else 0
        completion_rate = 0.0
        if novel.expected_word_count > 0:
            completion_rate = min(100.0, (total_words / novel.expected_word_count) * 100)
        latest_update = novel.updated_at.strftime("%Y-%m-%d") if novel.updated_at else ""

        summary = NovelSummary(
            total_words=total_words,
            total_chapters=total_chapters,
            avg_chapter_length=avg_length,
            completion_rate=round(completion_rate, 1),
            latest_update=latest_update
        )

        # 1. Chapter Word Count Distribution
        # We might want to limit this if there are too many chapters, or just send all.
        # Let's send all for now, frontend can handle or we can sample.
        chapter_dist = []
        # Sort by order if possible, but created_at is also fine. Let's try to sort by volume order then chapter order.
        # But for now, simple iteration.
        
        # Re-sort chapters by volume order and chapter order for distribution chart consistency
        # Assuming we fetched them. Actually, let's just use the order we got.
        
        for chapter in chapters:
            chapter_dist.append(ChapterWordCountData(
                chapter_title=chapter.title,
                word_count=chapter.word_count,
                volume_id=chapter.volume_id,
                volume_name=chapter.volume.title if chapter.volume else "Unknown"
            ))
            
        # 2. Writing Calendar & Daily Trend
        # Use DailyStatistic table for accurate daily tracking
        daily_stats = db.query(DailyStatistic).filter(
            DailyStatistic.novel_id == novel_id
        ).order_by(DailyStatistic.date).all()
        
        daily_counts = {}
        for stat in daily_stats:
            date_str = stat.date.strftime("%Y-%m-%d")
            daily_counts[date_str] = daily_counts.get(date_str, 0) + stat.word_count
            
        writing_calendar = [
            WritingCalendarData(date=date, count=count)
            for date, count in daily_counts.items()
        ]
        
        # Sort for trend
        sorted_dates = sorted(daily_counts.keys())
        daily_trend = [
            WordCountTrendData(date=date, count=daily_counts[date])
            for date in sorted_dates
        ]
        
        # 3. Word Cloud
        # Concatenate all content
        all_text = ""
        for chapter in chapters:
            if chapter.content:
                all_text += chapter.content
        
        # Tokenizer using jieba if available, else fallback
        tokens = []
        if jieba:
            # Use jieba for accurate Chinese word segmentation
            # cut_all=False for precise mode
            tokens = list(jieba.cut(all_text, cut_all=False))
            # Filter out tokens with length < 2 (single chars usually less meaningful in word cloud)
            # Also keep English words 2+ chars
            tokens = [t for t in tokens if len(t) >= 2 and (re.match(r'[\u4e00-\u9fa5]+', t) or re.match(r'[a-zA-Z]{2,}', t))]
        else:
            # Simple tokenizer fallback
            # Matches Chinese characters or English words (2+ letters)
            tokens = re.findall(r'[\u4e00-\u9fa5]|[a-zA-Z]{2,}', all_text)
        
        # Filter common stop words (Basic Chinese stop words)
        stop_words = {
            '的', '了', '是', '在', '我', '有', '和', '就', '不', '人', '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', '着', '没有', '看', '好', '自己', '这',
            '那', '听', '出来', '这个', '那个', '因为', '所以', '但是', '而且', '虽然', '或者', '如果', '就是', '不过', '还是', '只有', '只要', '我们', '你们', '他们', '她们', '它们',
            '什么', '怎么', '知道', '现在', '开始', '已经', '以为', '觉得', '可以', '可能', '时候', '这里', '那里', '哪里', '起来', '下来', '进去', '出来'
        }
        filtered_tokens = [t for t in tokens if t not in stop_words]
        
        counter = Counter(filtered_tokens)
        most_common = counter.most_common(100)
        
        word_cloud = [
            WordCloudData(text=word, value=count)
            for word, count in most_common
        ]

        # 4. Character Mentions
        characters = db.query(Character).filter(Character.novel_id == novel_id).all()
        character_mentions = []
        if characters and all_text:
            for char in characters:
                # Simple count of character name in full text
                count = all_text.count(char.name)
                if count > 0:
                    character_mentions.append(CharacterMentionData(name=char.name, count=count))
            # Sort by frequency
            character_mentions.sort(key=lambda x: x.count, reverse=True)
        
        return NovelStatistics(
            summary=summary,
            writing_calendar=writing_calendar,
            daily_trend=daily_trend,
            chapter_distribution=chapter_dist,
            word_cloud=word_cloud,
            character_mentions=character_mentions
        )

statistics_service = StatisticsService()
