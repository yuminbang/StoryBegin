# StoryBegin Automation Test Plan

## 1. Introduction
This document outlines the strategy for automated testing of the StoryBegin application. The goal is to ensure system stability, verify core functionality, and prevent regressions.

## 2. Test Scope
The automation testing will cover the following areas:

### 2.1 Backend (Priority: High)
- **Framework**: `pytest`
- **Type**: Integration Tests (API Level)
- **Coverage**:
  - **Authentication**: User registration, login, token verification.
  - **Core Business Logic**:
    - Novels Management (Create, Read, Update, Delete)
    - Chapters Management
  - **LLM Service**: Mocked tests to ensure service integration logic is correct without calling expensive APIs.

### 2.2 Frontend (Priority: Medium)
- **Framework**: `Playwright` (Python version for unified stack) or `Vitest` (if JS preferred).
- *Note: For this initial phase, we will focus on Backend API automation as it provides the highest ROI for system stability.*

## 3. Test Architecture
- **Location**: `backend/tests/`
- **Database**: Use a separate SQLite database for testing to avoid polluting the development database.
- **Dependency Injection**: Override FastAPI dependencies (e.g., `get_db`) to inject the test database session.

## 4. Test Environment
- **OS**: MacOS (Development Environment)
- **Python**: 3.x
- **Dependencies**: `pytest`, `pytest-asyncio`, `httpx`

## 5. Execution Strategy
- Tests will be run locally using the `pytest` command.
- A test report will be generated after execution.

## 6. Deliverables
1. Automated Test Scripts (`backend/tests/*.py`)
2. Test Execution Report (`TEST_REPORT.md`)
