"""Application settings, read from environment variables (see .env.example)."""
import os
from pathlib import Path


def _load_dotenv() -> None:
    """Load KEY=VALUE pairs from backend/.env if it exists (no extra dependency)."""
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()


class Settings:
    # PostgreSQL in production, e.g. postgresql+psycopg://user:pass@localhost:5432/moneymind
    # Falls back to a local SQLite file so the app runs with zero setup.
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./moneymind.db")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "change-me-in-production")
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))
    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if o.strip()
    ]
    # Optional: when set, low-confidence expense categories and the
    # financial insights summary are refined by an LLM (Claude).
    ANTHROPIC_API_KEY: str | None = os.getenv("ANTHROPIC_API_KEY") or None
    ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "10"))


settings = Settings()
