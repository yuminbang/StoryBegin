from sqlalchemy import Column, String, Text, JSON, DateTime, Float, Integer, Boolean
from sqlalchemy.sql import func
from ..core.database import Base
import uuid
import enum
from typing import Dict, List

def generate_uuid():
    return str(uuid.uuid4())

class AnalysisStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    ANALYZING = "analyzing"
    GENERATING = "generating"
    VALIDATING = "validating"
    OPTIMIZING = "optimizing"
    COMPLETED = "completed"
    FAILED = "failed"

class AuthorStyle(Base):
    __tablename__ = "author_styles"

    id = Column(String(36), primary_key=True, default=generate_uuid, index=True)
    user_id = Column(String(36), index=True)
    novel_id = Column(String(36), index=True, nullable=True)  # 关联小说
    name = Column(String(100), index=True) # User defined style name
    author_name = Column(String(100)) # Original author name
    description = Column(String(255), nullable=True)

    # Store samples. JSON list of strings
    sample_texts = Column(JSON, nullable=False) # Creation/Training samples
    test_samples = Column(JSON, nullable=True) # Validation/Test samples

    status = Column(String(50), default=AnalysisStatus.PENDING)

    # Analysis results
    style_features = Column(JSON, nullable=True) # JSON of extracted features
    generated_prompt = Column(Text, nullable=True) # The final prompt
    validation_text = Column(Text, nullable=True) # The generated text from the best validation run

    # Optimization tracking
    best_score = Column(Float, nullable=True)
    iteration_count = Column(Integer, default=0)
    optimization_log = Column(JSON, nullable=True) # History of scores and prompts

    # ========== B5 新增字段 ==========

    # 风格强度 (0.0 ~ 1.0)
    intensity = Column(Float, default=0.6)  # Subtle 0.3 / Moderate 0.6 / Strong 0.9

    # 是否为预置风格
    is_preset = Column(Boolean, default=False)

    # ========== 多维风格画像 ==========

    # 叙述维度
    narration_profile = Column(JSON, nullable=True)
    # {
    #   "perspective": "第一人称/第三人称",
    #   "closeness": 0.7,  # 贴身程度 0-1
    #   "inner_monologue_ratio": 0.3,  # 内心戏比例
    #   "narrator_preference": "全知/限制视角"
    # }

    # 语言维度
    language_profile = Column(JSON, nullable=True)
    # {
    #   "formality": 0.5,  # 书面化程度
    #   "long_short_sentence_ratio": 0.6,  # 长短句比例
    #   "colloquial_density": 0.3,  # 口语密度
    #   "metaphor_density": 0.4,  # 比喻密度
    #   "forbidden_words": ["xxx", "yyy"],  # 禁用词清单
    #   "forbidden_patterns": ["的...的...", "...了起来"]
    # }

    # 节奏维度
    pacing_profile = Column(JSON, nullable=True)
    # {
    #   "progress_interval": 1000,  # 每 N 字必须推进
    #   "turn_preference": 0.6,  # 转折偏好
    #   "info_increment_requirement": true  # 信息增量要求
    # }

    # 标记维度
    markers_profile = Column(JSON, nullable=True)
    # {
    #   "catchphrases": ["口头禅1", "口头禅2"],
    #   "common_images": ["常用意象1", "常用意象2"],
    #   "punctuation_habits": "...偏好",  # 标点习惯
    #   "dialogue_ending_preference": "对话结尾偏好"
    # }

    # 禁忌维度
    taboos_profile = Column(JSON, nullable=True)
    # {
    #   "template_expressions": ["模板化表达黑名单"],
    #   "ai_high_freq_words": ["禁用高频AI词汇"],
    #   "forbidden_structures": ["禁用句式"]
    # }

    # 多风格混合配置
    mixed_styles = Column(JSON, nullable=True)
    # [
    #   {"style_id": "xxx", "weight": 0.5},
    #   {"style_id": "yyy", "weight": 0.3}
    # ]

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


# 预置风格常量
class PresetStyle:
    JIN_YONG = "金庸"       # 金庸风格
    GU_LONG = "古龙"        # 古龙风格
    MAO_NI = "猫腻"         # 猫腻风格
    WU_ZEI = "乌贼"         # 爱潜水的乌贼风格
    TANG_JIA = "唐家三少"   # 唐家三少风格
    TOMATO = "我吃西红柿"   # 我吃西红柿风格
    YUN_CHE = "逆天邪神"    # 逆天邪神风格（玄幻爽文）

    @classmethod
    def all(cls):
        return [
            cls.JIN_YONG,
            cls.GU_LONG,
            cls.MAO_NI,
            cls.WU_ZEI,
            cls.TANG_JIA,
            cls.TOMATO,
            cls.YUN_CHE
        ]

    @classmethod
    def get_default_profile(cls, style_name: str) -> Dict:
        """获取预置风格的默认画像"""
        profiles = {
            cls.JIN_YONG: {
                "narration_profile": {
                    "perspective": "第三人称",
                    "closeness": 0.6,
                    "inner_monologue_ratio": 0.2,
                    "narrator_preference": "全知视角"
                },
                "language_profile": {
                    "formality": 0.8,
                    "long_short_sentence_ratio": 0.7,
                    "colloquial_density": 0.2,
                    "metaphor_density": 0.5,
                    "forbidden_words": [],
                    "forbidden_patterns": []
                },
                "pacing_profile": {
                    "progress_interval": 1200,
                    "turn_preference": 0.5,
                    "info_increment_requirement": True
                },
                "markers_profile": {
                    "catchphrases": ["且慢", "岂有此理", "大惊失色"],
                    "common_images": ["剑气纵横", "长啸一声"],
                    "punctuation_habits": "古典式",
                    "dialogue_ending_preference": "古风"
                },
                "taboos_profile": {
                    "template_expressions": [],
                    "ai_high_freq_words": ["突然", "瞬间", "猛然"],
                    "forbidden_structures": []
                }
            },
            cls.GU_LONG: {
                "narration_profile": {
                    "perspective": "第三人称",
                    "closeness": 0.8,
                    "inner_monologue_ratio": 0.3,
                    "narrator_preference": "限制视角"
                },
                "language_profile": {
                    "formality": 0.5,
                    "long_short_sentence_ratio": 0.3,  # 短句为主
                    "colloquial_density": 0.3,
                    "metaphor_density": 0.3,
                    "forbidden_words": [],
                    "forbidden_patterns": []
                },
                "pacing_profile": {
                    "progress_interval": 800,
                    "turn_preference": 0.7,
                    "info_increment_requirement": True
                },
                "markers_profile": {
                    "catchphrases": ["没有人", "他已"],
                    "common_images": ["冷", "快", "寂寞"],
                    "punctuation_habits": "极简",
                    "dialogue_ending_preference": "留白"
                },
                "taboos_profile": {
                    "template_expressions": [],
                    "ai_high_freq_words": ["突然", "瞬间"],
                    "forbidden_structures": []
                }
            },
            cls.MAO_NI: {
                "narration_profile": {
                    "perspective": "第三人称",
                    "closeness": 0.7,
                    "inner_monologue_ratio": 0.4,
                    "narrator_preference": "限制视角"
                },
                "language_profile": {
                    "formality": 0.6,
                    "long_short_sentence_ratio": 0.5,
                    "colloquial_density": 0.4,
                    "metaphor_density": 0.6,
                    "forbidden_words": [],
                    "forbidden_patterns": []
                },
                "pacing_profile": {
                    "progress_interval": 1000,
                    "turn_preference": 0.6,
                    "info_increment_requirement": True
                },
                "markers_profile": {
                    "catchphrases": [],
                    "common_images": ["尘埃", "光影"],
                    "punctuation_habits": "现代",
                    "dialogue_ending_preference": "自然"
                },
                "taboos_profile": {
                    "template_expressions": [],
                    "ai_high_freq_words": ["突然"],
                    "forbidden_structures": []
                }
            },
            # 逆天邪神风格 - 玄幻爽文
            cls.YUN_CHE: {
                "narration_profile": {
                    "perspective": "第三人称",
                    "closeness": 0.7,
                    "inner_monologue_ratio": 0.15,
                    "dialogue_ratio": 0.45,
                    "description_density": 0.3,
                    "action_focus": True
                },
                "language_profile": {
                    "formality": 0.6,
                    "long_short_sentence_ratio": 0.3,  # 短句为主
                    "colloquial_density": 0.4,
                    "metaphor_density": 0.15,
                    "adjective_density": 0.25,
                    "sentence_patterns": [
                        "短句为主，通常不超过20字",
                        "对话简洁，少带修饰语",
                        "动作描写干脆"
                    ]
                },
                "pacing_profile": {
                    "progress_interval": 800,
                    "turn_preference": 0.7,
                    "info_increment_requirement": True,
                    "rhythm_pattern": "快节奏，每段必有进展"
                },
                "markers_profile": {
                    "catchphrases": ["淡然", "淡淡道", "只是", "轻轻", "太慢了", "你输了"],
                    "common_images": ["演武场", "玄力", "境界", "宗门", "内门", "一招", "碾压", "震惊"],
                    "cool_point_markers": ["一招", "碾压", "全场寂静", "全场哗然", "震惊", "竟然"],
                    "punctuation_habits": "适度感叹号",
                    "dialogue_ending_preference": "简洁"
                },
                "taboos_profile": {
                    "template_expressions": ["眼中闪烁着", "嘴角勾起"],
                    "ai_high_freq_words": ["仿佛", "似乎", "如同", "宛如", "令人", "让人", "无比", "极其"],
                    "forbidden_structures": ["不仅...而且...", "之所以...是因为..."],
                    "writing_taboos": [
                        "冗长的心理和环境描写",
                        "主角话多、解释多",
                        "战斗场景拖沓",
                        "爽点不够直接"
                    ]
                },
                "cool_point_style": {
                    "description": "装逼打脸风格",
                    "patterns": [
                        "对手挑衅 → 主角淡然 → 一招制敌 → 全场震惊",
                        "反派话多 → 主角话少 → 实力碾压"
                    ]
                },
                "writing_guidelines": [
                    "开篇简洁，1-2句交代场景",
                    "对话直接，主角话少而精",
                    "动作干脆，不拖泥带水",
                    "爽点直接，一招制敌",
                    "结果迅速，全场震惊"
                ]
            }
        }
        return profiles.get(style_name, {})
