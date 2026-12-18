"""Runtime configuration, loaded from environment (and .env when present)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://recircle:recircle@localhost:5435/recircle")
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or None
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_VISION_MODEL = os.getenv("LLM_VISION_MODEL", "gpt-4o")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "20"))
SSE_STEP_DELAY = float(os.getenv("SSE_STEP_DELAY", "0.5"))
BUDGET_LIMIT_USD = 50.0
POLICY_VERSION = "v2.3"
EMBED_DIM = 384

UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


def live_enabled() -> bool:
    return bool(LLM_API_KEY)
