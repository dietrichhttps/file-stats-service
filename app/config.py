from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
FILES_DIR = DATA_DIR / "files"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    external_api_base: str = "http://91.199.149.128:18001"
    candidate_id: str = "candidate-local-001"
    database_url: str = f"sqlite+aiosqlite:///{DATA_DIR / 'app.db'}"
    files_dir: Path = FILES_DIR
    page_size: int = 20
    request_pause_seconds: float = 1.5


@lru_cache
def get_settings() -> Settings:
    return Settings()
