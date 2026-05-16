# 墨语 (StoryBegin)

一个集成了大语言模型能力的现代化小说创作辅助系统，旨在为创作者提供灵感启发、内容续写、情节优化和世界观管理等全方位支持。

## 🌟 项目亮点 (Features)
- **智能续写与灵感启发**：基于大语言模型，提供多维度的小说创作辅助。
- **世界观与角色管理**：完整的设定结构，帮助作者管理复杂的故事背景与人物关系。
- **现代化技术栈**：
  - **后端**: FastAPI, SQLAlchemy, Pydantic (Python)
  - **前端**: React, React Router, Axios, Vite (JavaScript)
  - **数据库**: SQLite (开发环境), 可无缝扩展至 PostgreSQL
- **自动化测试**：完善的测试覆盖，保障核心功能（如小说管理、认证流）的稳定性。

## 📂 项目结构

```text
StoryBegin/
├── backend/              # FastAPI后端
│   ├── main.py          # 后端入口文件
│   ├── requirements.txt # 后端依赖
│   └── app/             # 后端应用包 (包含 routes, models, schemas, services 等)
├── frontend/            # React前端
│   ├── package.json     # 前端依赖
│   ├── vite.config.js   # Vite配置
│   └── src/             # 前端源码 (包含 components, pages, hooks, services 等)
└── README.md            # 项目说明
```

## 🚀 快速开始

### 0. 配置环境变量

后端启动前建议复制示例配置并修改必要参数：

```bash
cp backend/.env.example backend/.env
```

请至少修改 `OPENAI_API_KEY` 和 `STORYBEGIN_ADMIN_PASSWORD`，不要把真实 `.env` 文件提交到 GitHub。

### 1. 使用 Docker 启动（推荐）

这是最简单的方式，无需配置复杂的环境。

**前置条件**：
- 安装 [Docker](https://www.docker.com/get-started)
- 安装 Docker Compose

**启动命令**：
在项目根目录下运行：
```bash
docker-compose up -d --build
```

**访问服务**：
- 前端页面：http://localhost
- 后端 API 文档：http://localhost:8000/docs

**常用运维命令**：
```bash
# 查看所有服务日志
docker-compose logs -f

# 停止服务
docker-compose down
```

### 2. 手动启动（开发模式）

#### 后端 (FastAPI)
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```
服务器将在 http://localhost:8000 运行

#### 前端 (React)
```bash
cd frontend
npm install
npm run dev
```
开发服务器将在 http://localhost:3000 运行

## 🧪 自动化测试
本项目包含完整的后端自动化测试套件。建议在独立的虚拟环境中运行：
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
pip install pytest pytest-asyncio httpx
pytest backend/tests -v
```
相关文档：[测试方案](TEST_PLAN.md) | [测试用例](TEST_CASES.md) | [测试报告](TEST_REPORT.md)

## 📄 许可证 (License)
MIT License
