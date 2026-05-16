import operator
from typing import Annotated, List, TypedDict, Union, Dict, Any
import uuid

# 注意：运行此脚本需要安装 langgraph
# pip install langgraph langchain-openai langchain-core

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.memory import MemorySaver

# ==========================================
# 1. 定义状态 (State)
# ==========================================
class AgentState(TypedDict):
    """
    小说写作工作流的状态对象。
    """
    # 消息历史，追加模式
    messages: Annotated[List[BaseMessage], operator.add]
    # 用户给定的初始灵感或大纲
    outline: str
    # 当前生成的章节草稿
    chapter_content: str
    # 审核员的反馈意见
    review_feedback: str
    # 下一步的行动指令 (continue, revise, approve)
    next_action: str
    # 修改轮次计数
    revision_count: int

# ==========================================
# 2. 模拟智能体节点 (Mock Agents)
# ==========================================

# 实际项目中，这里会调用 llm_service.generate_response
# 为了演示，我们使用简单的 print 和模拟返回

def outline_agent_node(state: AgentState):
    """大纲智能体：根据用户输入生成大纲"""
    print("\n--- 📋 Outliner Agent is planning ---")
    user_input = state["messages"][-1].content
    
    # 模拟生成大纲
    generated_outline = f"《{user_input[:10]}...》大纲：\n1. 主角登场\n2. 遭遇危机\n3. 解决危机"
    
    return {
        "outline": generated_outline,
        "messages": [AIMessage(content=f"已生成大纲：\n{generated_outline}")]
    }

def writer_agent_node(state: AgentState):
    """作家智能体：撰写正文或根据意见修改"""
    print("\n--- ✍️ Writer Agent is writing ---")
    outline = state.get("outline", "")
    feedback = state.get("review_feedback", "")
    revision_count = state.get("revision_count", 0)
    
    if feedback:
        print(f"   (正在根据反馈意见修改: {feedback})")
        content = f"这是修改后的章节内容 (v{revision_count + 1})... 解决了 '{feedback}' 的问题。"
    else:
        print(f"   (正在根据大纲撰写初稿)")
        content = f"这是第一章的初稿内容... 基于大纲: {outline[:20]}..."
    
    return {
        "chapter_content": content,
        "revision_count": revision_count + 1,
        "messages": [AIMessage(content=f"章节内容已更新 (v{revision_count + 1})")]
    }

def reviewer_agent_node(state: AgentState):
    """审核智能体：检查内容质量"""
    print("\n--- 🧐 Reviewer Agent is checking ---")
    content = state.get("chapter_content", "")
    
    # 模拟审核逻辑
    # 实际中会调用 LLM 检查逻辑漏洞、错别字等
    # 这里我们直接把控制权交给人类，或者模拟一个自动反馈
    
    return {
        "messages": [AIMessage(content="审核完成，请人类导演确认。")]
    }

def human_director_node(state: AgentState):
    """
    人类导演节点：这是一个占位符。
    实际逻辑是：Graph 在进入此节点前会暂停 (interrupt_before)，
    等待人类通过 update_state 更新状态后，再继续执行。
    """
    print("\n--- 🎬 Human Director is evaluating ---")
    # 这里不需要做任何事，因为控制流会被 interrupt 截断
    pass

# ==========================================
# 3. 定义路由逻辑 (Routing)
# ==========================================

def router(state: AgentState):
    """决定下一步去哪里"""
    action = state.get("next_action")
    
    if action == "approve":
        return "end"
    elif action == "revise":
        return "writer"
    
    # 默认逻辑
    return "end"

# ==========================================
# 4. 构建图 (Build Graph)
# ==========================================

workflow = StateGraph(AgentState)

# 添加节点
workflow.add_node("outliner", outline_agent_node)
workflow.add_node("writer", writer_agent_node)
workflow.add_node("reviewer", reviewer_agent_node)
workflow.add_node("director", human_director_node) # 人类节点

# 添加边 (Edges)
# Start -> Outliner -> Writer -> Reviewer -> Director
workflow.add_edge(START, "outliner")
workflow.add_edge("outliner", "writer")
workflow.add_edge("writer", "reviewer")
workflow.add_edge("reviewer", "director")

# 条件边：从 Director 出发，根据决定跳转
workflow.add_conditional_edges(
    "director",
    router,
    {
        "writer": "writer",  # 驳回修改 -> 回到作家
        "end": END           # 批准通过 -> 结束
    }
)

# 设置持久化 (Checkpointer)
memory = MemorySaver()

# 编译图
# 关键：设置 interrupt_before=["director"]，在进入导演节点前暂停
app = workflow.compile(
    checkpointer=memory,
    interrupt_before=["director"]
)

# ==========================================
# 5. 模拟运行 (Simulation)
# ==========================================

def run_demo():
    print("🚀 启动小说智能体写作系统 (LangGraph Demo)")
    print("说明：此 Demo 模拟了 [大纲] -> [写作] -> [审核] -> [人工干预] -> [修改/完成] 的流程。\n")

    # 模拟一个会话 ID
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    
    # 1. 启动任务
    initial_input = {
        "messages": [HumanMessage(content="写一个关于时间旅行的科幻故事")],
        "revision_count": 0
    }
    
    print(f"🔵 [System] 开始执行流 (Thread ID: {thread_id})...")
    # 执行直到暂停
    for event in app.stream(initial_input, config=config):
        pass 
    
    # 此时工作流应该暂停在 'director' 节点之前
    # 获取当前状态快照
    snapshot = app.get_state(config)
    print(f"\n⏸️ [System] 工作流已暂停，等待人类指令。")
    print(f"当前草稿内容: {snapshot.values.get('chapter_content')}")
    
    # 2. 模拟人类介入 (第一次：要求修改)
    print("\n👤 [Human] 导演介入：发现剧情太平淡，要求增加冲突。")
    feedback = "剧情太平淡了，加一点反派的戏份。"
    
    # 更新状态：注入反馈意见，并设置下一步动作为 'revise'
    app.update_state(
        config,
        {
            "review_feedback": feedback,
            "next_action": "revise",
            "messages": [HumanMessage(content=f"导演意见：{feedback}")]
        }
    )
    
    print("🔵 [System] 恢复执行 (Resume)...")
    # 继续执行 (None 表示从断点继续)
    for event in app.stream(None, config=config):
        pass

    # 再次暂停 (因为回到了 Writer -> Reviewer -> Director)
    snapshot = app.get_state(config)
    print(f"\n⏸️ [System] 工作流再次暂停。")
    print(f"当前草稿内容 (v{snapshot.values.get('revision_count')}): {snapshot.values.get('chapter_content')}")
    
    # 3. 模拟人类介入 (第二次：批准)
    print("\n👤 [Human] 导演介入：内容不错，批准。")
    
    app.update_state(
        config,
        {
            "next_action": "approve",
            "messages": [HumanMessage(content="批准通过")]
        }
    )
    
    print("🔵 [System] 恢复执行 (Resume)...")
    for event in app.stream(None, config=config):
        pass
        
    print("\n✅ [System] 流程结束。")

if __name__ == "__main__":
    try:
        run_demo()
    except ImportError:
        print("❌ 错误：请先安装 langgraph 和 langchain-core")
        print("pip install langgraph langchain-core")
    except Exception as e:
        print(f"❌ 运行出错: {e}")
