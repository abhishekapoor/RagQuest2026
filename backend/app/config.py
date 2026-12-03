import logging
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = PROJECT_ROOT / ".env"

if ENV_PATH.exists():
    load_dotenv(ENV_PATH)
else:
    load_dotenv()


def _resolve_existing_path(env_key: str, default_path: Path) -> Path:
    """Resolve an env path (relative to backend/ or project root), falling back to default_path if missing."""
    raw = os.getenv(env_key)
    if not raw:
        return default_path

    candidate = Path(raw)
    if not candidate.is_absolute():
        backend_rel = (PROJECT_ROOT / "backend" / candidate).resolve()
        root_rel = (PROJECT_ROOT / candidate).resolve()
        if backend_rel.exists():
            return backend_rel
        if root_rel.exists():
            return root_rel
    elif candidate.exists():
        return candidate

    return default_path


DATASET_DIR = _resolve_existing_path(
    "DATASET_PATH",
    PROJECT_ROOT / "data" / "mwi_dataset",
)
DOCUMENTS_DIR = DATASET_DIR / "documents"
EMAILS_DIR = DATASET_DIR / "emails"
SLACK_DIR = DATASET_DIR / "slack"
LOGS_DIR = DATASET_DIR / "logs"
MWI_DB_PATH = DATASET_DIR / "database" / "mwi_enterprise.db"

CHROMA_DIR = _resolve_existing_path(
    "CHROMA_PATH",
    PROJECT_ROOT / "chroma_db",
)

CHAT_MEMORY_DB_PATH = Path(
    os.getenv("CHAT_MEMORY_DB_PATH", str(PROJECT_ROOT / "chat_memory.db"))
)
FTS_DB_PATH = Path(
    os.getenv("FTS_DB_PATH", str(PROJECT_ROOT / "fts_index.db"))
)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
RERANK_MODEL_NAME = os.getenv(
    "RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2"
)

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "900"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))
DEFAULT_TOP_K = int(os.getenv("TOP_K", "5"))

# Retrieval tuning
RERANK_SCORE_THRESHOLD = float(os.getenv("RERANK_SCORE_THRESHOLD", "-2.5"))
RRF_K = int(os.getenv("RRF_K", "60"))

SOURCE_TYPES = ("document", "email", "email_attachment", "slack", "log")

# Per-source candidate retrieval caps to prevent 48k logs from crowding out other sources
PER_SOURCE_CANDIDATE_K = {
    "document": 8,
    "email": 8,
    "email_attachment": 5,
    "slack": 8,
    "log": 8,
}

# Per-source max items in final aggregated context
PER_SOURCE_FINAL_LIMIT = {
    "document": 4,
    "email": 4,
    "email_attachment": 2,
    "slack": 4,
    "log": 4,
}


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure UTF-8 safe logging for RagQuest."""
    logger = logging.getLogger("ragquest")
    if logger.handlers:
        return logger

    logger.setLevel(level)
    handler = logging.StreamHandler(stream=sys.stdout)
    if hasattr(handler.stream, "reconfigure"):
        try:
            handler.stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = configure_logging()
