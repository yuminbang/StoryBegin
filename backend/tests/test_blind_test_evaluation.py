"""
Tests for Blind Test Evaluation (D3)

测试：
- 盲测集构建
- 评测流程
- 分析报告
- 商业化检查
"""

import pytest
import os
import json
import tempfile
from datetime import datetime

os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


class TestContentType:
    """测试内容类型枚举"""

    def test_content_types(self):
        """测试内容类型"""
        from app.services.blind_test_evaluation import ContentType

        assert ContentType.AI_GENERATED.value == "ai_generated"
        assert ContentType.HUMAN_WRITTEN.value == "human_written"
        assert ContentType.MIXED.value == "mixed"


class TestEvaluationDimensions:
    """测试评测维度"""

    def test_dimensions(self):
        """测试维度枚举"""
        from app.services.blind_test_evaluation import EvaluationDimension

        dims = [d.value for d in EvaluationDimension]

        assert "流畅度" in dims
        assert "连贯性" in dims
        assert "创意性" in dims
        assert "AI痕迹" in dims


class TestTestCase:
    """测试测试用例"""

    def test_test_case_creation(self):
        """测试创建测试用例"""
        from app.services.blind_test_evaluation import TestCase, ContentType

        case = TestCase(
            id="test_1",
            content="测试内容",
            content_type=ContentType.AI_GENERATED,
            chapter_number=1,
            novel_id="novel_1"
        )

        assert case.id == "test_1"
        assert case.content == "测试内容"
        assert case.content_type == ContentType.AI_GENERATED


class TestEvaluationResult:
    """测试评测结果"""

    def test_evaluation_result_creation(self):
        """测试创建评测结果"""
        from app.services.blind_test_evaluation import (
            EvaluationResult, EvaluationDimension, ContentType
        )

        result = EvaluationResult(
            test_case_id="test_1",
            evaluator_id="evaluator_1",
            scores={
                EvaluationDimension.FLUENCY: 4.5,
                EvaluationDimension.COHERENCE: 4.0
            },
            guess_type=ContentType.AI_GENERATED,
            correct=True
        )

        assert result.test_case_id == "test_1"
        assert result.guess_type == ContentType.AI_GENERATED
        assert result.correct is True

    def test_average_score(self):
        """测试平均分计算"""
        from app.services.blind_test_evaluation import (
            EvaluationResult, EvaluationDimension
        )

        result = EvaluationResult(
            test_case_id="test_1",
            evaluator_id="evaluator_1",
            scores={
                EvaluationDimension.FLUENCY: 4.0,
                EvaluationDimension.COHERENCE: 5.0
            }
        )

        assert result.average_score == 4.5


class TestBlindTestBuilder:
    """测试盲测集构建器"""

    def test_add_ai_content(self):
        """测试添加 AI 内容"""
        from app.services.blind_test_evaluation import BlindTestBuilder, ContentType

        builder = BlindTestBuilder()
        builder.add_ai_content("AI 生成的内容", 1, "novel_1")

        assert len(builder._test_cases) == 1
        assert builder._test_cases[0].content_type == ContentType.AI_GENERATED

    def test_add_human_content(self):
        """测试添加人类内容"""
        from app.services.blind_test_evaluation import BlindTestBuilder, ContentType

        builder = BlindTestBuilder()
        builder.add_human_content("人类写作的内容", 1, "novel_1")

        assert len(builder._test_cases) == 1
        assert builder._test_cases[0].content_type == ContentType.HUMAN_WRITTEN

    def test_shuffle(self):
        """测试打乱顺序"""
        from app.services.blind_test_evaluation import BlindTestBuilder

        builder = BlindTestBuilder()
        for i in range(10):
            builder.add_ai_content(f"内容{i}", i, "novel_1")

        original_order = [tc.content for tc in builder._test_cases]
        builder.shuffle(seed=42)
        new_order = [tc.content for tc in builder._test_cases]

        # 打乱后顺序应该不同（概率性地）
        # 由于 seed 相同，结果应该是确定的

    def test_build_session(self):
        """测试构建会话"""
        from app.services.blind_test_evaluation import BlindTestBuilder

        builder = BlindTestBuilder()
        builder.add_ai_content("AI 内容", 1, "novel_1")
        builder.add_human_content("人类内容", 2, "novel_1")

        session = builder.build("测试会话")

        assert session.name == "测试会话"
        assert len(session.test_cases) == 2

    def test_export_import_json(self):
        """测试 JSON 导出导入"""
        from app.services.blind_test_evaluation import BlindTestBuilder

        builder = BlindTestBuilder()
        builder.add_ai_content("AI 内容", 1, "novel_1")
        builder.add_human_content("人类内容", 2, "novel_1")

        with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
            filepath = f.name

        try:
            builder.export_to_json(filepath)

            # 导入
            imported = BlindTestBuilder.import_from_json(filepath)

            assert len(imported._test_cases) == 2
        finally:
            os.unlink(filepath)


class TestEvaluator:
    """测试评测器"""

    def test_evaluate(self):
        """测试执行评测"""
        from app.services.blind_test_evaluation import (
            Evaluator, TestCase, ContentType, EvaluationDimension
        )

        evaluator = Evaluator("evaluator_1")
        test_case = TestCase(
            id="test_1",
            content="测试内容",
            content_type=ContentType.AI_GENERATED,
            chapter_number=1,
            novel_id="novel_1"
        )

        result = evaluator.evaluate(
            test_case=test_case,
            scores={
                EvaluationDimension.FLUENCY: 4.0,
                EvaluationDimension.AI_DETECTION: 3.0
            },
            guess_type=ContentType.AI_GENERATED,
            comments="测试评论"
        )

        assert result.evaluator_id == "evaluator_1"
        assert result.correct is True


class TestEvaluationSession:
    """测试评测会话"""

    def test_session_properties(self):
        """测试会话属性"""
        from app.services.blind_test_evaluation import (
            EvaluationSession, TestCase, ContentType, EvaluationResult, EvaluationDimension
        )

        test_cases = [
            TestCase("1", "内容1", ContentType.AI_GENERATED, 1, "n1"),
            TestCase("2", "内容2", ContentType.HUMAN_WRITTEN, 2, "n1")
        ]

        session = EvaluationSession(
            id="session_1",
            name="测试会话",
            test_cases=test_cases
        )

        assert session.completion_rate == 0

        # 添加结果
        session.results.append(EvaluationResult(
            test_case_id="1",
            evaluator_id="e1",
            scores={EvaluationDimension.FLUENCY: 4.0}
        ))

        assert session.completion_rate == 0.5

    def test_correct_rate(self):
        """测试正确率"""
        from app.services.blind_test_evaluation import (
            EvaluationSession, TestCase, ContentType, EvaluationResult, EvaluationDimension
        )

        test_cases = [
            TestCase("1", "内容1", ContentType.AI_GENERATED, 1, "n1"),
            TestCase("2", "内容2", ContentType.HUMAN_WRITTEN, 2, "n1")
        ]

        session = EvaluationSession(
            id="session_1",
            name="测试会话",
            test_cases=test_cases
        )

        # 添加正确和错误猜测
        session.results.append(EvaluationResult(
            test_case_id="1",
            evaluator_id="e1",
            scores={},
            guess_type=ContentType.AI_GENERATED,
            correct=True
        ))
        session.results.append(EvaluationResult(
            test_case_id="2",
            evaluator_id="e1",
            scores={},
            guess_type=ContentType.AI_GENERATED,
            correct=False
        ))

        assert session.correct_rate == 0.5


class TestEvaluationAnalyzer:
    """测试评测分析器"""

    def test_analyze_session(self):
        """测试分析会话"""
        from app.services.blind_test_evaluation import (
            EvaluationSession, TestCase, ContentType, EvaluationResult,
            EvaluationDimension, EvaluationAnalyzer
        )

        test_cases = [
            TestCase("1", "内容1", ContentType.AI_GENERATED, 1, "n1"),
            TestCase("2", "内容2", ContentType.HUMAN_WRITTEN, 2, "n1")
        ]

        session = EvaluationSession(
            id="session_1",
            name="测试会话",
            test_cases=test_cases
        )

        session.results.append(EvaluationResult(
            test_case_id="1",
            evaluator_id="e1",
            scores={
                EvaluationDimension.FLUENCY: 4.0,
                EvaluationDimension.COHERENCE: 4.5
            },
            guess_type=ContentType.AI_GENERATED,
            correct=True
        ))

        analysis = EvaluationAnalyzer.analyze_session(session)

        assert "correct_guess_rate" in analysis
        assert "dimension_scores" in analysis
        assert "quality_assessment" in analysis

    def test_generate_report(self):
        """测试生成报告"""
        from app.services.blind_test_evaluation import (
            EvaluationSession, TestCase, ContentType, EvaluationResult,
            EvaluationDimension, EvaluationAnalyzer
        )

        test_cases = [
            TestCase("1", "内容1", ContentType.AI_GENERATED, 1, "n1")
        ]

        session = EvaluationSession(
            id="session_1",
            name="测试会话",
            test_cases=test_cases
        )

        session.results.append(EvaluationResult(
            test_case_id="1",
            evaluator_id="e1",
            scores={
                EvaluationDimension.FLUENCY: 4.0,
                EvaluationDimension.COHERENCE: 4.5
            }
        ))

        report = EvaluationAnalyzer.generate_report(session)

        assert "盲测评测报告" in report
        assert "测试会话" in report


class TestCommercialReadinessChecker:
    """测试商业化就绪检查器"""

    def test_check_readiness_passed(self):
        """测试检查通过"""
        from app.services.blind_test_evaluation import CommercialReadinessChecker

        analysis = {
            "correct_guess_rate": 0.5,
            "dimension_scores": {
                "流畅度": {"average": 4.5},
                "连贯性": {"average": 4.2}
            }
        }

        results = CommercialReadinessChecker.check_readiness(analysis)

        assert results["blind_test_correct_rate"]["passed"] is True
        assert results["fluency_score"]["passed"] is True

    def test_check_readiness_failed(self):
        """测试检查失败"""
        from app.services.blind_test_evaluation import CommercialReadinessChecker

        analysis = {
            "correct_guess_rate": 0.9,  # 太高，AI 容易被识别
            "dimension_scores": {
                "流畅度": {"average": 3.0},  # 太低
                "连贯性": {"average": 3.5}
            }
        }

        results = CommercialReadinessChecker.check_readiness(analysis)

        assert results["blind_test_correct_rate"]["passed"] is False
        assert results["fluency_score"]["passed"] is False


class TestConvenienceFunctions:
    """测试便捷函数"""

    def test_create_blind_test_session(self):
        """测试创建盲测会话"""
        from app.services.blind_test_evaluation import create_blind_test_session

        ai_contents = [
            {"content": "AI 内容1", "chapter_number": 1, "novel_id": "n1"}
        ]
        human_contents = [
            {"content": "人类内容1", "chapter_number": 2, "novel_id": "n1"}
        ]

        session = create_blind_test_session(
            ai_contents=ai_contents,
            human_contents=human_contents,
            name="测试会话"
        )

        assert session.name == "测试会话"
        assert len(session.test_cases) == 2


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])