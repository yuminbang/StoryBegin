"""
Blind Test Evaluation Service - 盲测验证服务

实现：
- 盲测集构建
- 评测流程
- 评分系统
- 对比分析
"""

import os
import logging
import json
import random
from typing import Optional, List, Dict, Any
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import hashlib

logger = logging.getLogger(__name__)


class ContentType(Enum):
    """内容类型"""
    AI_GENERATED = "ai_generated"
    HUMAN_WRITTEN = "human_written"
    MIXED = "mixed"


class EvaluationDimension(Enum):
    """评测维度"""
    FLUENCY = "流畅度"
    COHERENCE = "连贯性"
    CREATIVITY = "创意性"
    EMOTION = "情感表达"
    AI_DETECTION = "AI痕迹"
    STYLE = "风格一致性"
    PLOT = "剧情吸引力"
    CHARACTER = "人物塑造"


@dataclass
class TestCase:
    """测试用例"""
    id: str
    content: str
    content_type: ContentType
    chapter_number: int
    novel_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class EvaluationResult:
    """评测结果"""
    test_case_id: str
    evaluator_id: str
    scores: Dict[EvaluationDimension, float]
    guess_type: Optional[ContentType] = None  # 评测者猜测的类型
    correct: Optional[bool] = None  # 猜测是否正确
    comments: str = ""
    evaluated_at: datetime = field(default_factory=datetime.now)

    @property
    def average_score(self) -> float:
        """平均分"""
        if not self.scores:
            return 0
        return sum(self.scores.values()) / len(self.scores)


@dataclass
class EvaluationSession:
    """评测会话"""
    id: str
    name: str
    test_cases: List[TestCase]
    results: List[EvaluationResult] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None

    @property
    def completion_rate(self) -> float:
        """完成率"""
        if not self.test_cases:
            return 0
        unique_evaluated = len(set(r.test_case_id for r in self.results))
        return unique_evaluated / len(self.test_cases)

    @property
    def correct_rate(self) -> float:
        """猜测正确率"""
        correct_guesses = sum(1 for r in self.results if r.correct)
        total_guesses = sum(1 for r in self.results if r.guess_type is not None)
        return correct_guesses / total_guesses if total_guesses > 0 else 0


class BlindTestBuilder:
    """
    盲测集构建器

    构建用于盲测的测试集
    """

    def __init__(self):
        self._test_cases: List[TestCase] = []

    def add_ai_content(
        self,
        content: str,
        chapter_number: int,
        novel_id: str,
        metadata: Optional[Dict] = None
    ):
        """添加 AI 生成内容"""
        case_id = self._generate_id(content)
        self._test_cases.append(TestCase(
            id=case_id,
            content=content,
            content_type=ContentType.AI_GENERATED,
            chapter_number=chapter_number,
            novel_id=novel_id,
            metadata=metadata or {}
        ))

    def add_human_content(
        self,
        content: str,
        chapter_number: int,
        novel_id: str,
        metadata: Optional[Dict] = None
    ):
        """添加人类写作内容"""
        case_id = self._generate_id(content)
        self._test_cases.append(TestCase(
            id=case_id,
            content=content,
            content_type=ContentType.HUMAN_WRITTEN,
            chapter_number=chapter_number,
            novel_id=novel_id,
            metadata=metadata or {}
        ))

    def _generate_id(self, content: str) -> str:
        """生成唯一 ID"""
        return hashlib.md5((content + str(datetime.now())).encode()).hexdigest()[:12]

    def shuffle(self, seed: Optional[int] = None):
        """随机打乱顺序"""
        if seed:
            random.seed(seed)
        random.shuffle(self._test_cases)

    def build(self, name: str) -> EvaluationSession:
        """构建评测会话"""
        session_id = hashlib.md5((name + str(datetime.now())).encode()).hexdigest()[:12]
        return EvaluationSession(
            id=session_id,
            name=name,
            test_cases=self._test_cases.copy()
        )

    def export_to_json(self, filepath: str):
        """导出到 JSON"""
        data = {
            "test_cases": [
                {
                    "id": tc.id,
                    "content": tc.content[:500] + "..." if len(tc.content) > 500 else tc.content,
                    "content_type": tc.content_type.value,
                    "chapter_number": tc.chapter_number,
                    "novel_id": tc.novel_id,
                    "metadata": tc.metadata
                }
                for tc in self._test_cases
            ]
        }
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    @classmethod
    def import_from_json(cls, filepath: str) -> 'BlindTestBuilder':
        """从 JSON 导入"""
        builder = cls()
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for tc_data in data.get("test_cases", []):
            content_type = ContentType(tc_data["content_type"])
            case = TestCase(
                id=tc_data["id"],
                content=tc_data["content"],
                content_type=content_type,
                chapter_number=tc_data["chapter_number"],
                novel_id=tc_data["novel_id"],
                metadata=tc_data.get("metadata", {})
            )
            builder._test_cases.append(case)

        return builder


class Evaluator:
    """
    评测器

    执行盲测评测
    """

    def __init__(self, evaluator_id: str):
        self.evaluator_id = evaluator_id

    def evaluate(
        self,
        test_case: TestCase,
        scores: Dict[EvaluationDimension, float],
        guess_type: Optional[ContentType] = None,
        comments: str = ""
    ) -> EvaluationResult:
        """执行评测"""
        correct = None
        if guess_type is not None:
            correct = (guess_type == test_case.content_type)

        return EvaluationResult(
            test_case_id=test_case.id,
            evaluator_id=self.evaluator_id,
            scores=scores,
            guess_type=guess_type,
            correct=correct,
            comments=comments
        )


class EvaluationAnalyzer:
    """
    评测分析器

    分析评测结果，生成报告
    """

    @staticmethod
    def analyze_session(session: EvaluationSession) -> Dict[str, Any]:
        """分析评测会话"""
        if not session.results:
            return {"error": "No evaluation results"}

        # 基本统计
        total_evaluations = len(session.results)
        unique_evaluators = len(set(r.evaluator_id for r in session.results))

        # 猜测正确率
        correct_rate = session.correct_rate

        # 各维度平均分
        dimension_scores = {}
        for dim in EvaluationDimension:
            scores = [r.scores.get(dim, 0) for r in session.results if dim in r.scores]
            if scores:
                dimension_scores[dim.value] = {
                    "average": sum(scores) / len(scores),
                    "min": min(scores),
                    "max": max(scores)
                }

        # 按内容类型分组
        ai_scores = []
        human_scores = []

        for result in session.results:
            # 找到对应的测试用例
            test_case = next((tc for tc in session.test_cases if tc.id == result.test_case_id), None)
            if test_case:
                if test_case.content_type == ContentType.AI_GENERATED:
                    ai_scores.append(result.average_score)
                else:
                    human_scores.append(result.average_score)

        # AI 检测率（如果正确率接近 50%，说明难以区分）
        ai_detection_rate = correct_rate

        # 综合评分
        overall_score = sum(d["average"] for d in dimension_scores.values()) / len(dimension_scores) if dimension_scores else 0

        return {
            "session_id": session.id,
            "session_name": session.name,
            "total_test_cases": len(session.test_cases),
            "total_evaluations": total_evaluations,
            "unique_evaluators": unique_evaluators,
            "completion_rate": session.completion_rate,
            "correct_guess_rate": correct_rate,
            "ai_detection_rate": ai_detection_rate,
            "dimension_scores": dimension_scores,
            "ai_content_avg_score": sum(ai_scores) / len(ai_scores) if ai_scores else 0,
            "human_content_avg_score": sum(human_scores) / len(human_scores) if human_scores else 0,
            "overall_score": overall_score,
            "quality_assessment": EvaluationAnalyzer._assess_quality(correct_rate, overall_score)
        }

    @staticmethod
    def _assess_quality(correct_rate: float, overall_score: float) -> str:
        """质量评估"""
        # 如果正确率接近 50%，说明 AI 生成内容难以被识别
        if correct_rate < 0.55:
            return "优秀 - AI 生成内容难以被识别"
        elif correct_rate < 0.7:
            return "良好 - AI 痕迹较轻"
        elif correct_rate < 0.85:
            return "一般 - 存在明显 AI 痕迹"
        else:
            return "需改进 - AI 痕迹明显"

    @staticmethod
    def generate_report(session: EvaluationSession, output_path: Optional[str] = None) -> str:
        """生成评测报告"""
        analysis = EvaluationAnalyzer.analyze_session(session)

        report = f"""
# 盲测评测报告

## 基本信息
- 会话名称: {analysis['session_name']}
- 测试用例数: {analysis['total_test_cases']}
- 评测总数: {analysis['total_evaluations']}
- 评测者数: {analysis['unique_evaluators']}
- 完成率: {analysis['completion_rate']:.1%}

## 核心指标
- 猜测正确率: {analysis['correct_guess_rate']:.1%}
- AI 检测率: {analysis['ai_detection_rate']:.1%}
- 综合评分: {analysis['overall_score']:.2f}/5

## 各维度评分
"""
        for dim, scores in analysis['dimension_scores'].items():
            report += f"- {dim}: {scores['average']:.2f} (范围: {scores['min']:.1f}-{scores['max']:.1f})\n"

        report += f"""
## 内容对比
- AI 生成内容平均分: {analysis['ai_content_avg_score']:.2f}
- 人类写作内容平均分: {analysis['human_content_avg_score']:.2f}

## 质量评估
{analysis['quality_assessment']}

---
报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""

        if output_path:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(report)

        return report


class CommercialReadinessChecker:
    """
    商业化就绪检查器

    验证系统是否达到商业化发布标准
    """

    CRITERIA = {
        "blind_test_correct_rate": {"target": 0.5, "description": "盲测猜测正确率 ≈ 50%"},
        "editor_score": {"target": 4.0, "description": "编辑评测综合评分 ≥ 4/5"},
        "fluency_score": {"target": 4.0, "description": "流畅度评分 ≥ 4/5"},
        "coherence_score": {"target": 4.0, "description": "连贯性评分 ≥ 4/5"},
        "ai_detection_score": {"target": 3.5, "description": "AI 痕迹评分（越低越好）"}
    }

    @classmethod
    def check_readiness(cls, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """检查商业化就绪状态"""
        results = {}

        # 检查猜测正确率
        correct_rate = analysis.get("correct_guess_rate", 0)
        results["blind_test_correct_rate"] = {
            "value": correct_rate,
            "target": cls.CRITERIA["blind_test_correct_rate"]["target"],
            "passed": abs(correct_rate - 0.5) <= 0.1,
            "description": cls.CRITERIA["blind_test_correct_rate"]["description"]
        }

        # 检查各维度评分
        dimension_scores = analysis.get("dimension_scores", {})

        for dim_key, dim_name in [
            ("fluency", "流畅度"),
            ("coherence", "连贯性")
        ]:
            if dim_name in dimension_scores:
                score = dimension_scores[dim_name]["average"]
                target = cls.CRITERIA.get(f"{dim_key}_score", {}).get("target", 4.0)
                results[f"{dim_key}_score"] = {
                    "value": score,
                    "target": target,
                    "passed": score >= target,
                    "description": f"{dim_name}评分 ≥ {target}/5"
                }

        # 总结
        all_passed = all(r.get("passed", False) for r in results.values())
        results["overall_ready"] = all_passed
        results["summary"] = "系统已达到商业化发布标准" if all_passed else "系统尚未达到商业化发布标准"

        return results


# 便捷函数
def create_blind_test_session(
    ai_contents: List[Dict[str, str]],
    human_contents: List[Dict[str, str]],
    name: str = "盲测会话",
    shuffle: bool = True
) -> EvaluationSession:
    """
    创建盲测会话

    Args:
        ai_contents: AI 生成内容列表 [{"content": "...", "chapter_number": 1, "novel_id": "..."}]
        human_contents: 人类写作内容列表
        name: 会话名称
        shuffle: 是否打乱顺序
    """
    builder = BlindTestBuilder()

    for item in ai_contents:
        builder.add_ai_content(
            content=item["content"],
            chapter_number=item.get("chapter_number", 1),
            novel_id=item.get("novel_id", ""),
            metadata=item.get("metadata", {})
        )

    for item in human_contents:
        builder.add_human_content(
            content=item["content"],
            chapter_number=item.get("chapter_number", 1),
            novel_id=item.get("novel_id", ""),
            metadata=item.get("metadata", {})
        )

    if shuffle:
        builder.shuffle()

    return builder.build(name)