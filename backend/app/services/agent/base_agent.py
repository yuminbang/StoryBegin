import logging
from typing import Dict, Any, Optional, List
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.tools import tool
from langchain_core.utils.function_calling import convert_to_openai_tool

# 引入已有的 LLM Service
from app.services.llm_service import llm_service
from app.services.agent.state import NovelWritingState

from app.core.database import SessionLocal

logger = logging.getLogger(__name__)

class BaseAgent:
    def __init__(self, name: str, role: str, system_prompt: str, model_config: Optional[Dict] = None, tools: List[Any] = None):
        self.name = name
        self.role = role
        self.system_prompt = system_prompt
        self.model_config = model_config or {}
        self.tools = tools or []

    async def invoke(self, state: NovelWritingState, user_input: str = None) -> Dict[str, Any]:
        """
        执行智能体的思考过程。
        """
        logger.info(f"🤖 Agent [{self.name}] is running...")
        
        # 1. 准备输入
        if not user_input:
            if state["messages"]:
                last_msg = state["messages"][-1]
                user_input = last_msg.content
            else:
                user_input = state.get("user_prompt", "")

        messages = state.get("messages", [])
        
        # 获取 callbacks (如果存在)
        callbacks = state.get("callbacks")
        
        # 2. 调用 LLM
        try:
            llm_config = state.get("llm_config")
            
            # 转换 tools 为 OpenAI 格式
            openai_tools = [convert_to_openai_tool(t) for t in self.tools] if self.tools else None
            
            # 使用 System User 调用
            with SessionLocal() as db:
                response = await llm_service.generate_response(
                    user_input=user_input,
                    system_prompt=self.system_prompt,
                    override_config=llm_config,
                    tools=openai_tools,
                    db=db,
                    user_id="system",
                    callbacks=callbacks
                )
            
            new_messages = []
            
            # 3. 处理 Tool Calls
            if hasattr(response, "tool_calls") and response.tool_calls:
                # LLM 想要调用工具
                # 添加 AIMessage (包含 tool_calls) 到历史
                ai_msg = response
                new_messages.append(ai_msg)
                
                # 记录思考过程消息
                tool_names = [tc["name"] for tc in response.tool_calls]
                new_messages.append(AIMessage(content=f"🤔 [{self.name}] 正在调用工具: {', '.join(tool_names)}..."))
                
                # 执行工具调用
                for tool_call in response.tool_calls:
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    tool_call_id = tool_call["id"]
                    
                    # 查找对应的 tool 函数
                    selected_tool = next((t for t in self.tools if t.name == tool_name), None)
                    
                    if selected_tool:
                        try:
                            logger.info(f"Executing tool: {tool_name} with args: {tool_args}")
                            
                            # 执行工具 (支持 callbacks)
                            # LangChain Tool.invoke 支持 config 参数
                            tool_config = {}
                            if callbacks:
                                tool_config["callbacks"] = callbacks
                                
                            tool_result = selected_tool.invoke(tool_args, config=tool_config)
                            
                            # 记录工具执行结果消息
                            # 注意：LangChain 标准是使用 ToolMessage，但在我们的前端展示中，暂时统一用 AIMessage 包装一下，或者前端适配
                            # 这里为了前端能看到，我们生成一个描述性的 AIMessage
                            new_messages.append(AIMessage(content=f"✅ [{self.name}] 工具 {tool_name} 执行成功:\n{str(tool_result)[:200]}..."))
                            
                        except Exception as e:
                            logger.error(f"Tool execution failed: {e}")
                            new_messages.append(AIMessage(content=f"❌ [{self.name}] 工具 {tool_name} 执行失败: {str(e)}"))
                    else:
                        new_messages.append(AIMessage(content=f"❌ 未找到工具: {tool_name}"))

                # 4. (可选) 如果执行了工具，再次调用 LLM 总结结果
                # 为了让 Agent 能基于工具结果给出最终回复 (比如 "已为您创建好章节...")
                # 这里暂时省略，直接返回工具执行日志作为回复的一部分
                
            else:
                # 普通文本回复
                if isinstance(response, str):
                    new_messages.append(AIMessage(content=response))
                else:
                    new_messages.append(response)
            
            logger.info(f"🤖 Agent [{self.name}] completed.")
            
            # 返回所有新产生的消息
            return {
                "messages": new_messages
            }
            
        except Exception as e:
            logger.error(f"Agent [{self.name}] failed: {e}")
            return {
                "messages": [AIMessage(content=f"Error: {str(e)}")]
            }

    async def run(self, input_text: str) -> str:
        """简单的直接调用接口，用于测试或非状态机场景"""
        return await llm_service.generate_response(
            user_input=input_text,
            system_prompt=self.system_prompt
        )
