# StoryBegin

StoryBegin is a modern AI-assisted novel writing platform. It helps writers turn ideas into structured stories by supporting inspiration capture, content drafting, plot refinement, character management, and worldbuilding workflows.

## Features
- **AI-assisted writing**: Generate, continue, and refine story content with large language models.
- **Worldbuilding and character management**: Organize complex settings, relationships, character profiles, and narrative context.
- **Structured writing workflow**: Manage novels, volumes, outlines, chapters, materials, techniques, and creative chains in one place.
- **Modern full-stack architecture**:
  - **Backend**: FastAPI, SQLAlchemy, Pydantic, Python
  - **Frontend**: React, React Router, Axios, Vite, JavaScript
  - **Database**: SQLite for local development, with room to extend to PostgreSQL or other production databases
- **Automated tests**: Backend tests cover core services such as authentication, novel management, workflow orchestration, and writing utilities.

## Project Structure

```text
StoryBegin/
├── backend/              # FastAPI backend
│   ├── main.py           # Backend entry point
│   ├── requirements.txt  # Python dependencies
│   └── app/              # Application package: routes, models, schemas, services, and core modules
├── frontend/             # React frontend
│   ├── package.json      # Frontend dependencies and scripts
│   ├── vite.config.js    # Vite configuration
│   └── src/              # Frontend source code
├── mcp/                  # MCP integration package
└── README.md             # Project documentation
```

## Quick Start

### 0. Configure Environment Variables

Before starting the backend, copy the example environment file and update the required values:

```bash
cp backend/.env.example backend/.env
```

At minimum, update `OPENAI_API_KEY` and `STORYBEGIN_ADMIN_PASSWORD`. Never commit real `.env` files to GitHub.

### 1. Run with Docker

Docker is the recommended way to run the project locally.

**Prerequisites**:
- Install [Docker](https://www.docker.com/get-started)
- Install Docker Compose

Run the following command from the project root:

```bash
docker-compose up -d --build
```

Services:
- Frontend: http://localhost
- Backend API docs: http://localhost:8000/docs

Common commands:

```bash
# View logs for all services
docker-compose logs -f

# Stop services
docker-compose down
```

### 2. Run Manually for Development

#### Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

The backend runs at http://localhost:8000.

#### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend development server runs at http://localhost:3000.

## Testing

The project includes backend automated tests. Run them in an isolated virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
pip install pytest pytest-asyncio httpx
pytest backend/tests -v
```

Related documents:
- [Test Plan](TEST_PLAN.md)
- [Test Cases](TEST_CASES.md)
- [Test Report](TEST_REPORT.md)

## Security Notes
- Do not commit `.env` files, private keys, database files, generated uploads, or local build artifacts.
- Configure administrator bootstrap credentials through `STORYBEGIN_ADMIN_USERNAME` and `STORYBEGIN_ADMIN_PASSWORD`.
- MCP test scripts read credentials from environment variables instead of hardcoded values.

## License

This project is released under the [MIT License](LICENSE).
