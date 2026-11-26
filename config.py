from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = BASE_DIR / ".env"

class Settings(BaseSettings):
    database_url : str
    ollama_base_url : str = "http://localhost:11434/v1"
    ollama_model : str = "smollm:360m"
    ollama_timeout_seconds : float = 30.0

    model_config = SettingsConfigDict(
        env_file=ENV_PATH
    )

@lru_cache
def get_settings():
    return Settings()

