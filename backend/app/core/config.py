from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from typing import Optional

class Settings(BaseSettings):
    # App Settings
    APP_NAME: str = "MoYu"
    API_V1_STR: str = "/api/v1"
    
    # Database
    DATABASE_URL: str = "mysql+pymysql://root:%40Qwer2004@localhost/storybegin?unix_socket=/tmp/mysql.sock&charset=utf8mb4"

    # Desktop Mode
    IS_DESKTOP: bool = False
    DESKTOP_DB_PATH: str = "storybegin.db"
    LICENSE_PUBLIC_KEY: str = "change-this-to-public-key" # For verifying licenses

    # Security
    SECRET_KEY: str = "your-secret-key-should-be-changed-in-prod"
    DESKTOP_SECRET_KEY: str = "storybegin-desktop-fixed-secret-key-2024" # Hardcoded secret for desktop mode
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # LLM Settings
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"  # Default to OpenAI, can be changed for other providers
    MODEL_NAME: str = "gpt-3.5-turbo"
    TEMPERATURE: float = 0.7
    TOP_P: float = 0.9
    SYSTEM_PROMPT: str = "You are a helpful assistant."

    # Vector Store Settings (ChromaDB)
    CHROMA_PERSIST_DIR: str = "./data/chroma"
    EMBEDDING_MODEL: str = "BAAI/bge-large-zh-v1.5"

    # Search API Settings
    SEARCH_PROVIDER: str = "tavily"  # tavily or serper
    TAVILY_API_KEY: Optional[str] = None
    SERPER_API_KEY: Optional[str] = None

    # Word Count Settings
    WORD_COUNT_TOLERANCE: int = 100
    MAX_WORD_COUNT_ITERATIONS: int = 3

    # Humanizer Settings
    HUMANIZER_ENABLED: bool = True
    HUMANIZER_INTENSITY: float = 0.6

    # QA Gate Settings
    QA_STRICT_MODE: bool = True
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )
    # Trigger reload for env update

@lru_cache
def get_settings():
    return Settings()