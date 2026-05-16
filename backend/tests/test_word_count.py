"""
Tests for Word Count Constraint System (A5)

测试字数硬约束系统：
- 字数预算分配
- 字数检查
- 补写策略
- 扩写和精简工具
"""

import pytest
import os
import asyncio
from unittest.mock import MagicMock

# 设置测试环境
os.environ["CHECKPOINT_DB_PATH"] = ":memory:"


class TestWordCountService:
    """测试 WordCountService"""

    def test_import_word_count_service(self):
        """测试导入 WordCountService"""
        from app.services.word_count import WordCountService

        assert WordCountService is not None

    def test_word_count_config(self):
        """测试字数配置"""
        from app.services.word_count import WordCountConfig

        config = WordCountConfig()

        assert config.TOLERANCE == 100
        assert config.MAX_ITERATIONS == 3
        assert config.ACCEPT_THRESHOLD == 0.1

    def test_count_words(self):
        """测试字数统计"""
        from app.services.word_count import WordCountService

        service = WordCountService()

        # 中文统计
        assert service.count_words("测试内容") == 4
        assert service.count_words("这是一段测试内容") == 8

        # 空内容
        assert service.count_words("") == 0
        assert service.count_words("   ") == 0

    def test_allocate_word_budget(self):
        """测试字数预算分配"""
        from app.services.word_count import WordCountService

        service = WordCountService()

        # 分配 3000 字到 6 个场景
        budgets = service.allocate_word_budget(3000, 6)

        assert len(budgets) == 6
        assert sum(budgets) >= 3000  # 至少达到目标

        # 每个场景字数在合理范围内
        for budget in budgets:
            assert budget >= 300  # 最小字数

    def test_check_word_count(self):
        """测试字数检查"""
        from app.services.word_count import WordCountService

        service = WordCountService()

        # 达标
        result = service.check_word_count(3000, 3000)
        assert result["achieved"] is True
        assert result["status"] in ["achieved", "exceeded"]

        # 不足
        result = service.check_word_count(2500, 3000)
        assert result["achieved"] is False
        assert result["status"] == "insufficient"

        # 接近（差距 < 10%）
        result = service.check_word_count(2800, 3000)
        assert result["status"] == "acceptable"


class TestExpansionStrategy:
    """测试扩写策略"""

    def test_generate_expansion_strategy(self):
        """测试生成扩写策略"""
        from app.services.word_count import WordCountService, ExpansionPriority

        service = WordCountService()

        strategies = service.generate_expansion_strategy(500)

        assert len(strategies) == 4

        # 检查优先级顺序
        priorities = [s["priority"] for s in strategies]
        assert "conflict" in priorities
        assert "cost" in priorities
        assert "information" in priorities
        assert "detail" in priorities

    def test_expansion_priority_order(self):
        """测试扩写优先级顺序"""
        from app.services.word_count import ExpansionPriority

        # conflict < cost < information < detail (按优先级)
        assert ExpansionPriority.CONFLICT.value == "conflict"
        assert ExpansionPriority.COST.value == "cost"
        assert ExpansionPriority.INFORMATION.value == "information"
        assert ExpansionPriority.DETAIL.value == "detail"

    def test_get_expansion_prompt(self):
        """测试获取扩写提示"""
        from app.services.word_count import WordCountService

        service = WordCountService()

        prompt = service.get_expansion_prompt(500, "当前内容...")

        assert "500" in prompt
        assert "优先级" in prompt
        assert "冲突" in prompt or "conflict" in prompt


class TestWordCountValidator:
    """测试字数验证器"""

    def test_validator_initialization(self):
        """测试验证器初始化"""
        from app.services.word_count import WordCountValidator

        validator = WordCountValidator()

        assert validator.service is not None

    def test_validate_chapter(self):
        """测试章节验证"""
        from app.services.word_count import WordCountValidator

        validator = WordCountValidator()

        # 达标内容
        content = "测试" * 1500  # 3000 字
        result = validator.validate_chapter(content, 3000)

        assert "valid" in result
        assert "actual_words" in result
        assert "target_words" in result

    def test_validate_beat_sheet(self):
        """测试 Beat Sheet 验证"""
        from app.services.word_count import WordCountValidator

        validator = WordCountValidator()

        beat_sheet = [
            {"target_words": 500},
            {"target_words": 500},
            {"target_words": 500},
            {"target_words": 500},
            {"target_words": 500},
            {"target_words": 500},
        ]

        result = validator.validate_beat_sheet(beat_sheet, 3000)

        assert "valid" in result
        assert "total_budget" in result

    def test_get_retry_info(self):
        """测试获取重试信息"""
        from app.services.word_count import WordCountValidator

        validator = WordCountValidator()

        content = "测试" * 1000  # 2000 字
        result = validator.get_retry_info(content, 3000, 0)

        assert "should_continue" in result
        assert "reason" in result


class TestExpansionIteration:
    """测试补写迭代"""

    def test_should_continue_expansion(self):
        """测试是否继续扩写"""
        from app.services.word_count import WordCountService

        service = WordCountService()

        # 字数已达标
        should_continue, reason = service.should_continue_expansion(0, 3000, 3000)
        assert should_continue is False

        # 字数不足，需要继续
        should_continue, reason = service.should_continue_expansion(0, 2500, 3000)
        assert should_continue is True

        # 达到最大迭代次数
        should_continue, reason = service.should_continue_expansion(3, 2500, 3000)
        assert should_continue is False

    def test_calculate_expansion_needed(self):
        """测试计算需要扩写的字数"""
        from app.services.word_count import WordCountService

        service = WordCountService()

        # 差 500 字
        needed = service.calculate_expansion_needed(2500, 3000)

        # 应该比差额多一点（加缓冲）
        assert needed >= 500


class TestWordCountTools:
    """测试字数工具"""

    def test_expand_content_function(self):
        """测试扩写函数"""
        from app.services.word_count import expand_content

        result = asyncio.run(expand_content("测试内容", 1000))

        assert "success" in result
        assert "current_words" in result

    def test_condense_content_function(self):
        """测试精简函数"""
        from app.services.word_count import condense_content

        # 超出目标的内容
        long_content = "测试" * 1000
        result = asyncio.run(condense_content(long_content, 500))

        assert "success" in result
        assert "excess" in result


class TestWordCountToolsRegistry:
    """测试字数工具注册"""

    def test_tools_defined(self):
        """测试工具定义"""
        from app.services.agent.tools import (
            expand_content_tool,
            condense_content_tool,
            validate_word_count_tool,
            allocate_word_budget_tool
        )

        assert expand_content_tool is not None
        assert condense_content_tool is not None
        assert validate_word_count_tool is not None
        assert allocate_word_budget_tool is not None

    def test_tools_in_planner_tools(self):
        """测试工具已添加到 Planner 工具列表"""
        from app.services.agent.tools import PLANNER_TOOLS

        tool_names = [t.name for t in PLANNER_TOOLS]

        assert "allocate_word_budget_tool" in tool_names

    def test_tools_in_writer_tools(self):
        """测试工具已添加到 Writer 工具列表"""
        from app.services.agent.tools import WRITER_TOOLS

        tool_names = [t.name for t in WRITER_TOOLS]

        assert "validate_word_count_tool" in tool_names
        assert "expand_content_tool" in tool_names
        assert "condense_content_tool" in tool_names

    def test_tools_in_editor_tools(self):
        """测试工具已添加到 Editor 工具列表"""
        from app.services.agent.tools import EDITOR_TOOLS

        tool_names = [t.name for t in EDITOR_TOOLS]

        assert "validate_word_count_tool" in tool_names
        assert "expand_content_tool" in tool_names


class TestWriterPromptUpdate:
    """测试 Writer 提示词更新"""

    def test_writer_prompt_has_word_count_requirements(self):
        """测试 Writer 提示词包含字数要求"""
        from app.services.agent.nodes import WRITER_AGENT_PROMPT

        assert "字数" in WRITER_AGENT_PROMPT
        assert "硬约束" in WRITER_AGENT_PROMPT
        assert "validate_word_count_tool" in WRITER_AGENT_PROMPT
        assert "expand_content_tool" in WRITER_AGENT_PROMPT
        assert "allocate_word_budget_tool" in WRITER_AGENT_PROMPT

    def test_writer_prompt_has_priority(self):
        """测试 Writer 提示词包含优先级"""
        from app.services.agent.nodes import WRITER_AGENT_PROMPT

        assert "冲突" in WRITER_AGENT_PROMPT
        assert "代价" in WRITER_AGENT_PROMPT
        assert "信息增量" in WRITER_AGENT_PROMPT or "信息" in WRITER_AGENT_PROMPT
        assert "细节" in WRITER_AGENT_PROMPT


class TestBeatAllocationIntegration:
    """测试 Beat 字数分配集成"""

    def test_beat_allocation_with_various_sizes(self):
        """测试不同场景数量的分配"""
        from app.services.word_count import WordCountService

        service = WordCountService()

        # 4 个场景
        budgets_4 = service.allocate_word_budget(2000, 4)
        assert len(budgets_4) == 4

        # 8 个场景
        budgets_8 = service.allocate_word_budget(4000, 8)
        assert len(budgets_8) == 8

    def test_minimum_word_count_enforcement(self):
        """测试最小字数强制"""
        from app.services.word_count import WordCountService, WordCountConfig

        config = WordCountConfig()
        service = WordCountService(config)

        # 即使目标很低，每个场景也至少有最小字数
        budgets = service.allocate_word_budget(500, 5)

        for budget in budgets:
            assert budget >= config.MIN_BEAT_WORDS


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])