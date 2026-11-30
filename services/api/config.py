"""Settings + a tiny .env loader (setdefault semantics: real environment
wins, .env fills gaps; safe inside containers where no .env exists)."""
import os
from pathlib import Path


def _env_candidates():
    yield Path.cwd() / ".env"
    here = Path(__file__).resolve()
    if len(here.parents) > 2:
        yield here.parents[2] / ".env"


def load_env():
    for candidate in _env_candidates():
        if candidate.exists():
            for line in candidate.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip())
            break


load_env()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_CHAT_MODEL = os.environ.get("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite")
GEMINI_EMBED_MODEL = os.environ.get("GEMINI_EMBED_MODEL", "gemini-embedding-001")
KB_MIN_SCORE = float(os.environ.get("KB_MIN_SCORE", "0.18"))
KB_TOP_K = int(os.environ.get("KB_TOP_K", "5"))
STORE_DIR = Path(os.environ.get("KB_STORE_DIR", "results/store"))
