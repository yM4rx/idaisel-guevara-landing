import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent

try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env", override=False)
except ImportError:
    pass

DEFAULT_CORS_ORIGINS = "http://localhost:4321,http://localhost:4322,https://ym4rx.github.io"
DEFAULT_CONTENT_ROOT = str(
    (REPO_ROOT / "src" / "content" / "services").resolve())
DEFAULT_DATABASE_URL = "sqlite:///./assistant.db"
DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite"
DEFAULT_MAX_TOKENS_PER_IP = 10_000


def _parse_cors(raw: str) -> list[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@dataclass
class Settings:
    google_api_key: str | None
    gemini_model: str
    database_url: str
    max_tokens_per_ip: int
    cors_origins: list[str]
    aden_api_key: str | None
    aden_api_url: str | None
    content_root: str
    public_api_url: str

    @classmethod
    def from_env(cls) -> "Settings":
        try:
            max_tokens = int(os.getenv("MAX_TOKENS_PER_IP",
                             str(DEFAULT_MAX_TOKENS_PER_IP)))
        except ValueError:
            max_tokens = DEFAULT_MAX_TOKENS_PER_IP
        return cls(
            google_api_key=os.getenv("GOOGLE_API_KEY") or None,
            gemini_model=os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
            database_url=os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL),
            max_tokens_per_ip=max_tokens,
            cors_origins=_parse_cors(
                os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)),
            aden_api_key=os.getenv("ADEN_API_KEY") or None,
            aden_api_url=os.getenv("ADEN_API_URL") or None,
            content_root=os.getenv("CONTENT_ROOT") or DEFAULT_CONTENT_ROOT,
            public_api_url=os.getenv(
                "PUBLIC_API_URL", "http://localhost:8000"),
        )


settings = Settings.from_env()
