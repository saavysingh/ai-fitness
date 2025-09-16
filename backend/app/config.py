from functools import lru_cache
from typing import Literal
from pydantic_settings import BaseSettings
from dotenv import load_dotenv
import os

load_dotenv()

class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    APP_NAME: str = "mylo-backend"
    ENV: Literal["local", "prod"] = os.getenv("ENV")
    LLM_PROVIDER: Literal["openai", "groq"] = os.getenv("LLM_PROVIDER")
    MONGODB_URI: str | None = os.getenv("MONGODB_URI")
    DB_NAME: str = os.getenv("DB_NAME", "mylo")

    class Config:
        env_file = ".env"

@lru_cache()
def get_settings() -> Settings:
    """Get cached application settings."""
    return Settings()
