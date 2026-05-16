from pydantic import BaseModel
from typing import List, Dict, Any

class WritingCalendarData(BaseModel):
    date: str
    count: int

class WordCountTrendData(BaseModel):
    date: str
    count: int

class ChapterWordCountData(BaseModel):
    chapter_title: str
    word_count: int
    volume_id: str
    volume_name: str

class WordCloudData(BaseModel):
    text: str
    value: int

class NovelSummary(BaseModel):
    total_words: int
    total_chapters: int
    avg_chapter_length: int
    completion_rate: float
    latest_update: str

class CharacterMentionData(BaseModel):
    name: str
    count: int

class NovelStatistics(BaseModel):
    summary: NovelSummary
    writing_calendar: List[WritingCalendarData]
    daily_trend: List[WordCountTrendData]
    chapter_distribution: List[ChapterWordCountData]
    word_cloud: List[WordCloudData]
    character_mentions: List[CharacterMentionData]
