from contextlib import closing
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.config import CHAT_MEMORY_DB_PATH, logger

_CONVERSATION_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,100}$")
MAX_HISTORY_LIMIT = 50


def validate_conversation_id(conversation_id: str) -> str:
    if not isinstance(conversation_id, str):
        raise ValueError("conversation_id must be a string")
    cid = conversation_id.strip()
    if not _CONVERSATION_ID_RE.match(cid):
        raise ValueError(
            "Invalid conversation_id: use 1-100 alphanumeric, '_', '-', '.', or ':' characters"
        )
    return cid


def get_connection(db_path: Path | str | None = None):
    target = Path(db_path or CHAT_MEMORY_DB_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(target, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_memory(db_path: Path | str | None = None):
    with closing(get_connection(db_path)) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                metadata_json TEXT,
                created_at TEXT NOT NULL
            )
        """)

        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(chat_messages)").fetchall()
        }
        if "metadata_json" not in cols:
            conn.execute("ALTER TABLE chat_messages ADD COLUMN metadata_json TEXT")
            logger.info("Migrated chat_messages table with metadata_json column.")

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_chat_conversation
            ON chat_messages(conversation_id, id)
        """)


def save_message(
    conversation_id: str,
    role: str,
    content: str,
    metadata: dict | None = None,
    db_path: Path | str | None = None,
):
    cid = validate_conversation_id(conversation_id)
    if role not in ("user", "assistant"):
        raise ValueError("Invalid message role")

    metadata_json = (
        json.dumps(metadata, ensure_ascii=False)
        if metadata is not None
        else None
    )

    with closing(get_connection(db_path)) as conn, conn:
        conn.execute(
            """
            INSERT INTO chat_messages
            (conversation_id, role, content, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                cid,
                role,
                content,
                metadata_json,
                datetime.now(timezone.utc).isoformat(),
            ),
        )


def get_history(
    conversation_id: str,
    limit: int = 10,
    include_metadata: bool = False,
    db_path: Path | str | None = None,
) -> list[dict]:
    cid = validate_conversation_id(conversation_id)
    safe_limit = max(1, min(int(limit), MAX_HISTORY_LIMIT))

    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT role, content, metadata_json, created_at
            FROM chat_messages
            WHERE conversation_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (cid, safe_limit),
        ).fetchall()

    history = []
    for row in reversed(rows):
        item = {
            "role": row["role"],
            "content": row["content"],
            "created_at": row["created_at"],
        }
        if include_metadata and row["metadata_json"]:
            try:
                item["result"] = json.loads(row["metadata_json"])
            except json.JSONDecodeError:
                item["result"] = None
        history.append(item)
    return history
