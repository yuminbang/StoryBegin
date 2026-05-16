import asyncio
import json
from typing import Dict, Any, AsyncGenerator, List
from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.outputs import LLMResult

class StreamManager:
    """
    单例模式，管理所有正在进行的任务的消息队列。
    """
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(StreamManager, cls).__new__(cls)
            cls._instance._queues = {} # task_id -> asyncio.Queue
        return cls._instance

    def create_queue(self, task_id: str):
        """
        显式创建 Queue，用于在任务开始前预占位，防止丢包。
        """
        if task_id not in self._queues:
            self._queues[task_id] = asyncio.Queue()

    def get_queue(self, task_id: str) -> asyncio.Queue:
        if task_id not in self._queues:
            self._queues[task_id] = asyncio.Queue()
        return self._queues[task_id]
        
    async def put_event(self, task_id: str, event_type: str, data: Any):
        if task_id in self._queues:
            # 统一封装为 SSE 格式的数据包
            try:
                # Ensure data is JSON serializable
                json_data = json.dumps(data, ensure_ascii=True)
            except Exception as e:
                # Fallback for any serialization error
                print(f"Serialization error in stream_manager: {e}")
                try:
                    json_data = json.dumps(str(data), ensure_ascii=True)
                except Exception:
                    json_data = '"[Serialization Error]"'

            message = {
                "event": event_type,
                "data": json_data
            }
            await self._queues[task_id].put(message)

    def remove_queue(self, task_id: str):
        if task_id in self._queues:
            del self._queues[task_id]

stream_manager = StreamManager()


class StreamingCallbackHandler(AsyncCallbackHandler):
    """
    LangChain Callback Handler，将事件转换为 SSE 消息放入 StreamManager。
    """
    def __init__(self, task_id: str):
        self.task_id = task_id
        self.manager = stream_manager

    async def on_chat_model_start(
        self, serialized: Dict[str, Any], messages: List[List[Any]], **kwargs: Any
    ) -> Any:
        """Run when LLM starts running."""
        # 尝试从 metadata 获取 agent 名称
        metadata = kwargs.get("metadata", {})
        agent_name = metadata.get("agent_name")
        
        if agent_name:
             await self.manager.put_event(self.task_id, "agent_start", {
                "agent": agent_name,
                "model": serialized.get("name")
            })
        
        await self.manager.put_event(self.task_id, "llm_start", {"model": serialized.get("name")})

    async def on_llm_new_token(self, token: str, **kwargs: Any) -> Any:
        """Run on new LLM token. Only available when streaming is enabled."""
        await self.manager.put_event(self.task_id, "token", token)

    async def on_llm_end(self, response: LLMResult, **kwargs: Any) -> Any:
        """Run when LLM ends running."""
        await self.manager.put_event(self.task_id, "llm_end", {})

    async def on_tool_start(
        self, serialized: Dict[str, Any], input_str: str, **kwargs: Any
    ) -> Any:
        """Run when tool starts running."""
        run_id = str(kwargs.get("run_id", ""))
        tool_name = serialized.get("name")
        
        # Filter out "search" tool if it's implicitly called and not useful to show
        # But here we show all tools
        
        await self.manager.put_event(self.task_id, "tool_start", {
            "tool": tool_name, 
            "input": input_str,
            "run_id": run_id
        })

    async def on_tool_end(self, output: Any, **kwargs: Any) -> Any:
        """Run when tool ends running."""
        run_id = str(kwargs.get("run_id", ""))
        
        # Handle ToolMessage or other objects with content attribute
        if hasattr(output, "content"):
            final_output = output.content
        else:
            final_output = output
            
        # Ensure output is JSON serializable
        try:
            json.dumps(final_output)
        except (TypeError, OverflowError):
            final_output = str(final_output)

        await self.manager.put_event(self.task_id, "tool_end", {
            "output": final_output,
            "run_id": run_id
        })

    async def on_chain_error(
        self, error: BaseException, **kwargs: Any
    ) -> Any:
        """Run when chain errors."""
        await self.manager.put_event(self.task_id, "task_error", str(error))
