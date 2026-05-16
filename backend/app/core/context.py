from contextvars import ContextVar
from typing import Optional

# ContextVar to store the current user ID for the request/task context
# This allows tools and deep service layers to access the user ID without passing it through every function call
current_user_id_ctx: ContextVar[Optional[str]] = ContextVar("current_user_id", default=None)

# ContextVar for task_id (Agent Task UUID) - for creation chain logging
current_task_id_ctx: ContextVar[Optional[str]] = ContextVar("current_task_id", default=None)

# ContextVar for novel_id - for creation chain logging
current_novel_id_ctx: ContextVar[Optional[str]] = ContextVar("current_novel_id", default=None)
