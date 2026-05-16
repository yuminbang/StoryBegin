from langgraph.graph import StateGraph, END, START
from langgraph.prebuilt import ToolNode, tools_condition

from app.services.agent.state import NovelWritingState
from app.services.agent.nodes import (
    director_node,
    outline_agent_node,
    world_builder_node,
    character_agent_node,
    chapter_planner_node,
    writer_agent_node,
    reviewer_agent_node,
    editor_agent_node,
    general_assistant_node
)
from app.services.agent.tools import (
    ALL_TOOLS,
    OUTLINE_TOOLS,
    WORLD_TOOLS,
    CHARACTER_TOOLS,
    PLANNER_TOOLS,
    WRITER_TOOLS,
    REVIEWER_TOOLS,
    EDITOR_TOOLS,
    INSPIRATION_TOOLS_IMPL,
    STYLE_TOOLS_IMPL,
    STYLE_APPLICATION_TOOLS_IMPL,
    TECHNIQUE_TOOLS_IMPL,
    MATERIAL_TOOLS_IMPL,
    RESEARCHER_TOOLS_IMPL,
)

# Define Tool Nodes
outline_tools_node = ToolNode(OUTLINE_TOOLS + INSPIRATION_TOOLS_IMPL + RESEARCHER_TOOLS_IMPL)
world_tools_node = ToolNode(WORLD_TOOLS + INSPIRATION_TOOLS_IMPL + RESEARCHER_TOOLS_IMPL)
character_tools_node = ToolNode(CHARACTER_TOOLS + INSPIRATION_TOOLS_IMPL + RESEARCHER_TOOLS_IMPL)
planner_tools_node = ToolNode(PLANNER_TOOLS + RESEARCHER_TOOLS_IMPL)
writer_tools_node = ToolNode(WRITER_TOOLS + STYLE_TOOLS_IMPL + STYLE_APPLICATION_TOOLS_IMPL + TECHNIQUE_TOOLS_IMPL + MATERIAL_TOOLS_IMPL + INSPIRATION_TOOLS_IMPL + RESEARCHER_TOOLS_IMPL)
reviewer_tools_node = ToolNode(REVIEWER_TOOLS + RESEARCHER_TOOLS_IMPL)
editor_tools_node = ToolNode(EDITOR_TOOLS + STYLE_TOOLS_IMPL + RESEARCHER_TOOLS_IMPL)
general_tools_node = ToolNode(ALL_TOOLS)

# --- Workflow Builder ---
def create_workflow_graph():
    """创建工作流图结构（不含 checkpointer）"""
    workflow = StateGraph(NovelWritingState)

    # 1. Add Nodes
    workflow.add_node("director", director_node)

    workflow.add_node("outline_agent", outline_agent_node)
    workflow.add_node("world_builder", world_builder_node)
    workflow.add_node("character_agent", character_agent_node)
    workflow.add_node("chapter_planner", chapter_planner_node)
    workflow.add_node("writer_agent", writer_agent_node)
    workflow.add_node("reviewer_agent", reviewer_agent_node)
    workflow.add_node("editor_agent", editor_agent_node)
    workflow.add_node("general_assistant", general_assistant_node)

    workflow.add_node("outline_tools", outline_tools_node)
    workflow.add_node("world_tools", world_tools_node)
    workflow.add_node("character_tools", character_tools_node)
    workflow.add_node("planner_tools", planner_tools_node)
    workflow.add_node("writer_tools", writer_tools_node)
    workflow.add_node("reviewer_tools", reviewer_tools_node)
    workflow.add_node("editor_tools", editor_tools_node)
    workflow.add_node("general_tools", general_tools_node)

    # 2. Start -> Director
    workflow.add_edge(START, "director")

    # 3. Director Routing
    def route_director(state: NovelWritingState):
        return state.get("next_node", "general_assistant")

    workflow.add_conditional_edges(
        "director",
        route_director,
        {
            "outline_agent": "outline_agent",
            "world_builder": "world_builder",
            "character_agent": "character_agent",
            "chapter_planner": "chapter_planner",
            "writer_agent": "writer_agent",
            "reviewer_agent": "reviewer_agent",
            "editor_agent": "editor_agent",
            "general_assistant": "general_assistant"
        }
    )

    # 4. Agent -> Tools or End
    workflow.add_conditional_edges(
        "outline_agent",
        tools_condition,
        {"tools": "outline_tools", "__end__": END}
    )
    workflow.add_conditional_edges(
        "world_builder",
        tools_condition,
        {"tools": "world_tools", "__end__": END}
    )
    workflow.add_conditional_edges(
        "character_agent",
        tools_condition,
        {"tools": "character_tools", "__end__": END}
    )
    workflow.add_conditional_edges(
        "chapter_planner",
        tools_condition,
        {"tools": "planner_tools", "__end__": END}
    )
    workflow.add_conditional_edges(
        "writer_agent",
        tools_condition,
        {"tools": "writer_tools", "__end__": END}
    )
    workflow.add_conditional_edges(
        "reviewer_agent",
        tools_condition,
        {"tools": "reviewer_tools", "__end__": END}
    )
    workflow.add_conditional_edges(
        "editor_agent",
        tools_condition,
        {"tools": "editor_tools", "__end__": END}
    )
    workflow.add_conditional_edges(
        "general_assistant",
        tools_condition,
        {"tools": "general_tools", "__end__": END}
    )

    # 5. Tools -> Back to Agent
    workflow.add_edge("outline_tools", "outline_agent")
    workflow.add_edge("world_tools", "world_builder")
    workflow.add_edge("character_tools", "character_agent")
    workflow.add_edge("planner_tools", "chapter_planner")
    workflow.add_edge("writer_tools", "writer_agent")
    workflow.add_edge("reviewer_tools", "reviewer_agent")
    workflow.add_edge("editor_tools", "editor_agent")
    workflow.add_edge("general_tools", "general_assistant")

    return workflow


# 持久化工作流管理器
class PersistentWorkflowManager:
    """
    管理持久化工作流的生命周期

    使用异步上下文管理器模式，确保 checkpointer 正确初始化和清理
    """

    def __init__(self):
        self._workflow = None
        self._checkpointer_ctx = None
        self._checkpointer = None

    async def __aenter__(self):
        """进入上下文，初始化 checkpointer 并编译工作流"""
        from app.services.checkpointer import init_checkpointer

        # 初始化 checkpointer
        self._checkpointer_ctx, self._checkpointer = await init_checkpointer()

        # 编译工作流
        workflow = create_workflow_graph()
        self._workflow = workflow.compile(checkpointer=self._checkpointer)

        return self._workflow

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """退出上下文，清理资源"""
        if self._checkpointer_ctx:
            await self._checkpointer_ctx.__aexit__(exc_type, exc_val, exc_tb)
        self._workflow = None
        self._checkpointer = None
        self._checkpointer_ctx = None
        return False


# 全局工作流实例（延迟初始化）
_compiled_workflow = None
_checkpointer_context = None
_init_lock = None


async def get_workflow():
    """
    获取编译后的工作流实例（带持久化）

    首次调用时初始化 checkpointer 并编译工作流
    """
    global _compiled_workflow, _checkpointer_context, _init_lock

    # 创建锁（如果不存在）
    if _init_lock is None:
        import asyncio
        _init_lock = asyncio.Lock()

    async with _init_lock:
        if _compiled_workflow is None:
            from app.services.checkpointer import init_checkpointer

            # 初始化 checkpointer
            _checkpointer_context, checkpointer = await init_checkpointer()

            # 编译工作流
            workflow = create_workflow_graph()
            _compiled_workflow = workflow.compile(checkpointer=checkpointer)

    return _compiled_workflow


async def close_workflow():
    """关闭工作流并清理资源"""
    global _compiled_workflow, _checkpointer_context

    if _checkpointer_context:
        await _checkpointer_context.__aexit__(None, None, None)

    _compiled_workflow = None
    _checkpointer_context = None


def create_workflow():
    """
    创建工作流（同步版本，用于兼容旧代码）

    注意：此版本使用内存 checkpointer，不持久化
    生产环境应使用 get_workflow() 获取持久化版本
    """
    from langgraph.checkpoint.memory import MemorySaver

    workflow = create_workflow_graph()
    memory = MemorySaver()

    return workflow.compile(checkpointer=memory)


# 为了兼容现有代码，提供一个同步入口点
# 实际使用时，agent_service 会调用 get_workflow() 获取持久化版本
agent_workflow = create_workflow()
