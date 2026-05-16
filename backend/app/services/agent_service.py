
import uuid
import logging
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from langchain_core.messages import HumanMessage

from app.models.agent_workflow import WritingTask, TaskStatus
from app.schemas.agent_workflow import TaskCreateRequest, HumanInputRequest, TaskAction
from app.core.context import current_user_id_ctx, current_task_id_ctx, current_novel_id_ctx

logger = logging.getLogger(__name__)

import asyncio
from app.services.stream_manager import StreamingCallbackHandler, stream_manager

class AgentWorkflowService:
    def __init__(self):
        # 延迟初始化，使用 get_workflow() 获取持久化版本
        self._workflow = None

    async def _get_workflow(self):
        """获取持久化工作流实例"""
        if self._workflow is None:
            from app.services.agent.workflow import get_workflow
            self._workflow = await get_workflow()
        return self._workflow

    async def start_task(self, db: Session, request: TaskCreateRequest, user_id: str) -> WritingTask:
        """
        启动一个新的写作任务 (Conversational)
        """
        # Set context for tools
        token = current_user_id_ctx.set(user_id)
        current_task_id_ctx.set(None)  # Will be set below
        current_novel_id_ctx.set(request.novel_id)
        
        # 1. 生成 task_uuid 和 thread_id
        task_uuid = str(uuid.uuid4())
        thread_id = str(uuid.uuid4())

        # Set task_id context for tools
        current_task_id_ctx.set(task_uuid)
        
        # 2. 创建 DB 记录
        # 提取标题（前50个字符）
        title = request.user_prompt[:50] if request.user_prompt else "New Conversation"
        if len(request.user_prompt) > 50:
            title += "..."
            
        db_task = WritingTask(
            task_uuid=task_uuid,
            user_id=user_id,
            novel_id=request.novel_id,
            chapter_id=request.chapter_id,
            title=title,
            status=TaskStatus.PLANNING,
            thread_id=thread_id,
            current_node="supervisor" # 初始节点
        )
        db.add(db_task)
        db.commit()
        db.refresh(db_task)
        
        # 3. 初始化 LangGraph 状态
        config = {"configurable": {"thread_id": thread_id}}
        
        # 准备 Callback Handler
        # Ensure queue exists to capture initial events - EXPLICITLY CREATE IT
        stream_manager.create_queue(task_uuid)
        callback_handler = StreamingCallbackHandler(task_id=task_uuid)
        
        initial_input = {
            "messages": [HumanMessage(content=request.user_prompt)],
            "novel_id": request.novel_id,
            "task_id": task_uuid,  # 传递任务ID用于创作链路日志
            # "callbacks": [callback_handler] # 不能放入 state
        }
        
        # 4. 异步启动执行 (Background Task)
        asyncio.create_task(self._run_workflow(db_task.id, initial_input, config, callback_handler, user_id=user_id))
            
        return db_task

    async def _run_workflow(self, db_task_id: int, input_data: dict, config: dict, callback_handler: StreamingCallbackHandler, user_id: str = None):
        """
        后台执行 Workflow 逻辑
        """
        from app.core.database import SessionLocal

        # Ensure context is set in this async task
        if user_id:
            current_user_id_ctx.set(user_id)

        # Set task_id and novel_id from input_data
        if input_data.get("task_id"):
            current_task_id_ctx.set(input_data["task_id"])
        if input_data.get("novel_id"):
            current_novel_id_ctx.set(input_data["novel_id"])

        logger.info(f"Starting workflow for task {callback_handler.task_id} in background... User ID: {current_user_id_ctx.get()}")
        
        run_config = config.copy()
        run_config["callbacks"] = [callback_handler]
        
        try:
            # 获取持久化工作流
            workflow = await self._get_workflow()

            # 触发 stream
            async for event in workflow.astream(input_data, config=run_config):
                for node_name, state_update in event.items():
                    await callback_handler.manager.put_event(callback_handler.task_id, "node_update", {"node": node_name})
            
            # 运行结束，更新 DB 状态
            with SessionLocal() as db:
                db_task = db.query(WritingTask).filter(WritingTask.id == db_task_id).first()
                if db_task:
                    await self._sync_state_to_db(db, db_task)
            
            # 发送结束信号
            await callback_handler.manager.put_event(callback_handler.task_id, "workflow_end", {})
            
        except Exception as e:
            import traceback
            error_detail = f"{str(e)}\n{traceback.format_exc()}"
            logger.error(f"Error in background workflow: {error_detail}")
            await callback_handler.manager.put_event(callback_handler.task_id, "task_error", str(e))
            with SessionLocal() as db:
                db_task = db.query(WritingTask).filter(WritingTask.id == db_task_id).first()
                if db_task:
                    db_task.status = TaskStatus.FAILED
                    db_task.error_message = error_detail[:2000]  # Limit to 2000 chars
                    db.commit()

    async def provide_human_input(self, db: Session, task_uuid: str, input_data: HumanInputRequest, user_id: str):
        """
        向工作流发送人类指令/消息 (Chat)
        """
        db_task = db.query(WritingTask).filter(WritingTask.task_uuid == task_uuid, WritingTask.user_id == user_id).first()
        if not db_task:
            raise ValueError("Task not found")

        # Set context for tools
        if db_task.user_id:
            current_user_id_ctx.set(db_task.user_id)
        current_task_id_ctx.set(task_uuid)
        if db_task.novel_id:
            current_novel_id_ctx.set(db_task.novel_id)
            
        config = {"configurable": {"thread_id": db_task.thread_id}, "recursion_limit": 100}
        
        # 准备 Callback
        # Ensure queue exists - EXPLICITLY CREATE IT
        stream_manager.create_queue(task_uuid)
        callback_handler = StreamingCallbackHandler(task_id=task_uuid)
        
        # 构造输入消息
        # 兼容旧的前端请求：如果 action 是 revise 且有 feedback，使用 feedback
        # 如果 action 是 approve，发送 "Proceed" 或 "Approve"
        content = input_data.feedback if input_data.feedback else input_data.action.value
        
        # 更新 input
        input_update = {
            "messages": [HumanMessage(content=content)],
            # 显式注入上下文，防止 State 丢失或未持久化
            "novel_id": db_task.novel_id,
            "chapter_id": db_task.chapter_id,
            "task_id": task_uuid,  # 传递任务ID用于创作链路日志
        }
        
        # 恢复执行 (Resume)
        db_task.status = TaskStatus.WRITING # 临时状态
        db.commit()
        
        # 异步后台运行
        asyncio.create_task(self._run_workflow(db_task.id, input_update, config, callback_handler, user_id=db_task.user_id))
            
        return db_task

    async def get_tasks(self, db: Session, user_id: str, novel_id: Optional[str] = None, limit: int = 20, offset: int = 0):
        """
        获取任务列表
        """
        query = db.query(WritingTask).filter(WritingTask.user_id == user_id)
        
        if novel_id:
            query = query.filter(WritingTask.novel_id == novel_id)
        
        # Sort by updated_at desc
        total = query.count()
        tasks = query.order_by(WritingTask.updated_at.desc()).limit(limit).offset(offset).all()
        
        items = []
        for t in tasks:
            # Try to get a summary or first message for display
            # This is expensive if we do it for every item, maybe just rely on created_at for now
            # Or fetch basic state
            
            items.append({
                "task_id": t.task_uuid,
                "title": t.title or "Untitled Conversation",
                "status": t.status,
                "current_node": t.current_node,
                "created_at": t.created_at,
                "updated_at": t.updated_at,
            })
            
        return {
            "total": total,
            "items": items
        }

    async def delete_task(self, db: Session, task_uuid: str, user_id: str) -> bool:
        """
        删除任务
        """
        db_task = db.query(WritingTask).filter(WritingTask.task_uuid == task_uuid, WritingTask.user_id == user_id).first()
        if not db_task:
            return False
            
        db.delete(db_task)
        db.commit()
        return True

    async def get_task_status(self, db: Session, task_uuid: str, user_id: str):
        """
        获取任务当前状态 (LangGraph Snapshot + DB Info)
        """
        db_task = db.query(WritingTask).filter(WritingTask.task_uuid == task_uuid, WritingTask.user_id == user_id).first()
        if not db_task:
            return None
        
        config = {"configurable": {"thread_id": db_task.thread_id}, "recursion_limit": 100}

        try:
            # 获取持久化工作流
            workflow = await self._get_workflow()
            snapshot = await workflow.aget_state(config)
            
            # 提取关键信息
            state_values = snapshot.values if snapshot.values else {}
            
            # 只要 workflow 停止了 (没有 next steps)，就认为是等待输入
            waiting_for_input = not snapshot.next
            
            # 更新 DB 状态
            if waiting_for_input and db_task.status != TaskStatus.INTERRUPTED and db_task.status != TaskStatus.COMPLETED and db_task.status != TaskStatus.FAILED:
                # 只有在非终态时才认为是 INTERRUPTED (Waiting for input)
                # 其实 Conversational Agent 永远是 INTERRUPTED (Waiting for user)
                db_task.status = TaskStatus.INTERRUPTED
                db.commit()
            
            # 尝试从 state 中提取 outline 和 content (如果 agent 把它们存入了 state)
            # 注意：新的 assistant_node 可能没有显式更新 outline 字段，除非 tool 做了
            # 但 tool 更新的是 DB，state 里可能没有
            # 我们可以通过 DB 查询最新的 chapter content / outline
            # 或者让 Tool 更新 State (Agent 自动处理)
            
            # 暂时从 state 取，如果没有则为 None
            outline = state_values.get("outline")
            chapter_content = state_values.get("chapter_content")
            
            # Serialize messages for frontend
            raw_messages = state_values.get("messages", [])
            serialized_messages = []
            
            latest_message_content = None
            if raw_messages:
                last_msg = raw_messages[-1]
                latest_message_content = getattr(last_msg, "content", "") if not isinstance(last_msg, dict) else last_msg.get("content", "")

            for msg in raw_messages:
                # Simple serialization
                msg_type = "unknown"
                tool_calls = []
                tool_call_id = None
                
                content = getattr(msg, "content", "")
                if not content and isinstance(msg, dict):
                     content = msg.get("content", "")
                
                # Check for tool calls in dict
                if isinstance(msg, dict):
                     if "tool_calls" in msg:
                         tool_calls = msg["tool_calls"]
                     if "tool_call_id" in msg:
                         tool_call_id = msg["tool_call_id"]
                
                # Ensure content is JSON serializable
                try:
                    import json
                    json.dumps(content)
                except (TypeError, OverflowError):
                    content = str(content)
                
                msg_type = "unknown" # Default
                
                if hasattr(msg, "type"):
                    if msg.type == "human":
                        msg_type = "user"
                    elif msg.type == "ai":
                        msg_type = "ai"
                        if hasattr(msg, "tool_calls") and msg.tool_calls:
                            tool_calls = msg.tool_calls
                    elif msg.type == "system":
                        msg_type = "system"
                    elif msg.type == "tool":
                        msg_type = "tool_result"
                        tool_call_id = getattr(msg, "tool_call_id", None)
                elif isinstance(msg, dict):
                    # Fallback for dict
                    msg_type = msg.get("type", "unknown")
                    if msg_type == "human": msg_type = "user"
                
                # Final check for name
                msg_name = getattr(msg, "name", None)
                if not msg_name and isinstance(msg, dict):
                    msg_name = msg.get("name")

                serialized_messages.append({
                    "type": msg_type,
                    "content": content,
                    "name": msg_name,
                    "tool_calls": tool_calls,
                    "tool_call_id": tool_call_id
                })

            return {
                "task_id": db_task.task_uuid,
                "status": db_task.status,
                "current_node": db_task.current_node,
                "error_message": db_task.error_message,
                "waiting_for_input": waiting_for_input,
                "outline": outline,
                "chapter_content": chapter_content,
                "latest_message": latest_message_content,
                "messages": serialized_messages,
                "created_at": db_task.created_at,
                "updated_at": db_task.updated_at
            }
            
        except Exception as e:
            logger.error(f"Error fetching state: {e}")
            return {
                "task_id": db_task.task_uuid,
                "status": db_task.status,
                "error": "Failed to retrieve workflow state",
                "created_at": db_task.created_at,
                "updated_at": db_task.updated_at
            }

    async def _sync_state_to_db(self, db: Session, db_task: WritingTask):
        """
        Helper: 将 LangGraph 的当前状态同步到 SQL 数据库
        """
        config = {"configurable": {"thread_id": db_task.thread_id}, "recursion_limit": 100}

        # 获取持久化工作流
        workflow = await self._get_workflow()
        snapshot = await workflow.aget_state(config)
        
        if not snapshot.next:
            # 没有下一步，说明是等待用户输入
            db_task.status = TaskStatus.INTERRUPTED
        else:
            db_task.status = TaskStatus.WRITING
                
        db.commit()

agent_service = AgentWorkflowService()
