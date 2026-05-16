# 小说智能体写作 (Novel Agent Writing) 功能开发清单

本清单基于 **LangGraph + FastAPI** 架构，将功能拆解为可独立开发和验证的步骤。

## Phase 1: 基础设施与数据层 (Foundation & Data Layer)

### 1.1 环境配置与依赖管理 (Environment Setup)
*   **目标**: 确保开发环境具备 LangGraph 等必要库。
*   **操作**:
    *   在 `backend/requirements.txt` 中添加 `langgraph`, `langchain-chroma` (用于向量库), `chromadb`.
    *   运行 `pip install -r backend/requirements.txt`.
*   **验证**: 运行 `python -c "import langgraph; print(langgraph.__version__)"` 无报错。

### 1.2 数据库模型设计 (Database Models)
*   **目标**: 创建存储智能体设定和写作任务进度的表。
*   **操作**:
    *   在 `backend/app/models/` 下新建 `agent_workflow.py`.
    *   定义 `WritingTask` 模型: 存储 `task_id`, `novel_id`, `chapter_id`, `status` (planning/writing/reviewing/completed), `current_node`, `memory_snapshot`.
    *   定义 `AgentProfile` 模型: 存储 `name`, `role`, `system_prompt`, `model_config`.
*   **验证**: 运行 `alembic revision --autogenerate` 生成迁移脚本并应用，检查数据库中是否生成新表。

### 1.3 Pydantic 交互模型 (Schemas)
*   **目标**: 定义 API 请求和响应的数据结构。
*   **操作**:
    *   在 `backend/app/schemas/` 下新建 `agent_workflow.py`.
    *   定义 `TaskCreateRequest`, `TaskStatusResponse`, `HumanInputRequest`.
    *   定义 `AgentState` TypedDict (用于 LangGraph 内部状态传递).

## Phase 2: 核心智能体与工作流 (Core Agents & Workflow)

### 2.1 智能体基类与 LLM 集成 (Base Agent Wrapper)
*   **目标**: 封装 `LLMService`，使其能被 LangGraph 节点方便调用。
*   **操作**:
    *   在 `backend/app/services/agent/` (新建目录) 下创建 `base_agent.py`.
    *   实现 `BaseAgent` 类，包含 `invoke(state: AgentState) -> dict` 方法。
    *   集成 `app.services.llm_service`，支持传入 system prompt 和 user input。
*   **验证**: 编写单元测试，实例化一个 `BaseAgent`，调用 `invoke` 并打印 LLM 返回结果。

### 2.2 定义图状态 (Define Graph State)
*   **目标**: 明确智能体之间传递的数据结构。
*   **操作**:
    *   在 `backend/app/services/agent/state.py` 中定义 `NovelWritingState` (继承 TypedDict).
    *   包含字段: `messages`, `outline`, `chapter_content`, `critique`, `revision_count`, `next_step`.

### 2.3 实现各角色节点 (Implement Agent Nodes)
*   **目标**: 实现 Outliner, Writer, Reviewer, Director 的具体业务逻辑。
*   **操作**:
    *   在 `backend/app/services/agent/nodes.py` 中实现函数:
        *   `outline_node(state)`: 调用 LLM 生成大纲。
        *   `writer_node(state)`: 调用 LLM 生成正文。
        *   `reviewer_node(state)`: 调用 LLM 生成评审意见。
        *   `director_node(state)`: 人类介入节点 (空操作，等待 input)。
*   **验证**: 编写测试脚本，手动构造 `state` 输入，分别调用每个 node 函数，检查输出是否符合预期。

### 2.4 构建 LangGraph 工作流 (Build the Graph)
*   **目标**: 将节点串联成有环图，并设置持久化。
*   **操作**:
    *   在 `backend/app/services/agent/workflow.py` 中创建 `NovelWritingWorkflow` 类。
    *   使用 `StateGraph` 添加节点和边。
    *   配置 `MemorySaver` (或 SqliteSaver) 用于持久化状态。
    *   设置 `interrupt_before=["director"]` 以支持 Human-in-the-loop.
*   **验证**: 运行一个模拟脚本，启动 workflow，打印出图的执行路径，确保能流转到 director 节点并暂停。

## Phase 3: API 服务层 (Service & API Layer)

### 3.1 工作流服务封装 (Workflow Service)
*   **目标**: 提供启动、查询、恢复工作流的业务接口。
*   **操作**:
    *   在 `backend/app/services/agent_service.py` 中实现 `AgentWorkflowService`.
    *   方法: `start_task(novel_id, input)`, `get_task_status(task_id)`, `provide_human_input(task_id, action, feedback)`.
    *   管理 `thread_id` 与 `task_id` 的映射。

### 3.2 API 路由实现 (API Endpoints)
*   **目标**: 暴露 HTTP 接口供前端调用。
*   **操作**:
    *   在 `backend/app/routes/agent_workflow.py` 中定义路由:
        *   `POST /api/agent/tasks`: 创建新写作任务。
        *   `GET /api/agent/tasks/{task_id}`: 获取当前状态和生成内容。
        *   `POST /api/agent/tasks/{task_id}/input`: 发送人类指令 (approve/revise)。
*   **验证**: 使用 Postman 或 Swagger UI 调用接口，模拟完整的“创建 -> 查询 -> 暂停 -> 反馈 -> 完成”流程。

## Phase 4: 前端集成 (Frontend Integration)

### 4.1 智能体工作台 UI (Agent Workbench)
*   **目标**: 提供可视化的交互界面。
*   **操作**:
    *   新建 `frontend/src/views/AgentWritingView.jsx`.
    *   左侧: 显示当前大纲/设定。
    *   中间: 显示实时生成的章节内容 (Markdown 渲染)。
    *   右侧: 交互面板 (显示 Agent 状态，提供 "Approve" / "Revise" 按钮)。

### 4.2 API 调用与状态同步
*   **目标**: 前端轮询任务状态并更新 UI。
*   **操作**:
    *   在 `frontend/src/lib/api.js` 添加 agent 相关接口。
    *   使用 React Query 或 `setInterval` 轮询任务状态。
    *   处理 `interrupted` 状态，弹出对话框让用户输入反馈。

## Phase 5: 高级功能 (Advanced - Optional for MVP)

### 5.1 向量记忆集成 (Vector Memory)
*   **目标**: 让 Agent 能记住之前的剧情和设定。
*   **操作**:
    *   集成 `ChromaDB`。
    *   在 `Writer` 节点前增加 `Retrieve` 步骤，检索相关设定。
    *   在章节完成后，将摘要存入向量库。

---

**建议开发顺序**: 1.1 -> 1.2 -> 1.3 -> 2.1 -> 2.2 -> 2.3 -> 2.4 -> 3.1 -> 3.2 -> 4.1 -> 4.2
