from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Transform2Shape Studio"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    DATABASE_URL: str = "sqlite+aiosqlite:///./storage/transform2shape.db"
    STORAGE_PATH: str = "./storage"
    MAX_UPLOAD_SIZE_MB: int = 50
    ALLOWED_EXTENSIONS: str = ".png,.jpg,.jpeg"

    AI_PROVIDER: str = "stable_fast_3d"
    AI_API_URL: str = ""
    AI_API_KEY: str = ""
    RUNPOD_ENDPOINT_ID: str = ""
    RUNPOD_API_KEY: str = ""
    AI_MODEL_NAME: str = "stabilityai/stable-fast-3d"
    AI_TIMEOUT: int = 300
    AI_ENABLED: bool = False

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    @property
    def storage_root(self) -> Path:
        path = Path(self.STORAGE_PATH)
        if not path.is_absolute():
            path = (ROOT_DIR / path).resolve()
        return path

    @property
    def uploads_dir(self) -> Path:
        return self.storage_root / "uploads"

    @property
    def processed_dir(self) -> Path:
        return self.storage_root / "processed"

    @property
    def models_dir(self) -> Path:
        return self.storage_root / "models"

    @property
    def exports_dir(self) -> Path:
        return self.storage_root / "exports"

    @property
    def allowed_extensions_list(self) -> List[str]:
        return [ext.strip().lower() for ext in self.ALLOWED_EXTENSIONS.split(",") if ext.strip()]

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def resolved_database_url(self) -> str:
        if self.DATABASE_URL.startswith("sqlite+aiosqlite:///./"):
            rel = self.DATABASE_URL.replace("sqlite+aiosqlite:///./", "")
            abs_db = (ROOT_DIR / rel).resolve()
            return f"sqlite+aiosqlite:///{abs_db.as_posix()}"
        return self.DATABASE_URL

    @property
    def resolved_runpod_url(self) -> str:
        url = self.AI_API_URL.strip()
        if url and "<YOUR_" not in url:
            return url
        ep = self.RUNPOD_ENDPOINT_ID.strip()
        if ep and "<YOUR_" not in ep:
            return f"https://api.runpod.ai/v2/{ep}"
        return ""

    @property
    def resolved_runpod_key(self) -> str:
        key = self.AI_API_KEY.strip()
        if key and "<YOUR_" not in key:
            return key
        rp_key = self.RUNPOD_API_KEY.strip()
        if rp_key and "<YOUR_" not in rp_key:
            return rp_key
        return ""

    @property
    def is_runpod_configured(self) -> bool:
        return bool(
            self.AI_ENABLED
            and self.resolved_runpod_url
            and self.resolved_runpod_key
        )

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY.strip() and "<YOUR_" not in self.GEMINI_API_KEY)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def ensure_storage_directories(settings: Settings | None = None) -> None:
    cfg = settings or get_settings()
    for directory in (
        cfg.storage_root,
        cfg.uploads_dir,
        cfg.processed_dir,
        cfg.models_dir,
        cfg.exports_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)
