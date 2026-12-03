import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from app.config import DOCUMENTS_DIR, EMAILS_DIR, LOGS_DIR, SLACK_DIR
from app.ingestion.document_extractor import extract_document
from app.ingestion.pdf_extractor import extract_pdf_pages
from app.retrieval.sql_search import execute_readonly_query, get_connection

router = APIRouter(prefix="/api/sources", tags=["Sources"])

_RESOLVED_DOCS = DOCUMENTS_DIR.resolve()
_RESOLVED_ATTACHMENTS = (EMAILS_DIR / "attachments").resolve()
_RESOLVED_LOGS = LOGS_DIR.resolve()


@lru_cache(maxsize=1)
def _load_emails_map() -> dict[str, dict]:
    path = EMAILS_DIR / "emails.json"
    if not path.exists():
        return {}
    emails = json.loads(path.read_text(encoding="utf-8"))
    return {em["email_id"]: em for em in emails}


@lru_cache(maxsize=1)
def _load_slack_data() -> tuple[dict[str, dict], dict[str, dict], dict[str, dict], list[dict]]:
    msgs_path = SLACK_DIR / "messages.json"
    if not msgs_path.exists():
        return {}, {}, {}, []
    messages = json.loads(msgs_path.read_text(encoding="utf-8"))
    channels = json.loads((SLACK_DIR / "channels.json").read_text(encoding="utf-8"))
    users = json.loads((SLACK_DIR / "users.json").read_text(encoding="utf-8"))
    return (
        {m["message_id"]: m for m in messages},
        {c["channel_id"]: c for c in channels},
        {u["user_id"]: u for u in users},
        messages,
    )


@router.get("/email/{email_id}")
def get_email_detail(email_id: str):
    emails = _load_emails_map()
    email = emails.get(email_id)
    if not email:
        raise HTTPException(status_code=404, detail="Email not found")

    thread_id = email.get("thread_id")
    thread_messages = [
        {
            "email_id": em["email_id"],
            "timestamp_utc": em.get("timestamp_utc"),
            "sender": em.get("sender"),
            "subject": em.get("subject"),
        }
        for em in emails.values()
        if thread_id and em.get("thread_id") == thread_id
    ]

    return {
        "source_type": "email",
        "source_id": email_id,
        "citation": f"[EMAIL: {email_id}]",
        "metadata": {
            "email_id": email_id,
            "thread_id": thread_id,
            "timestamp": email.get("timestamp_utc"),
            "sender": email.get("sender"),
            "recipients": email.get("recipients", []),
            "cc": email.get("cc", []),
            "subject": email.get("subject"),
            "attachments": email.get("attachments", []),
        },
        "content": email.get("body", ""),
        "thread": thread_messages,
    }


@router.get("/email_attachment/{record_id:path}")
def get_attachment_detail(record_id: str):
    email_id = None
    filename = record_id
    if ":" in record_id:
        email_id, filename = record_id.split(":", 1)

    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid attachment filename")

    file_path = (_RESOLVED_ATTACHMENTS / filename).resolve()
    if not file_path.is_relative_to(_RESOLVED_ATTACHMENTS) or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Attachment not found")

    parent_email = _load_emails_map().get(email_id) if email_id else None
    content = file_path.read_text(encoding="utf-8", errors="replace")

    return {
        "source_type": "email_attachment",
        "source_id": record_id,
        "filename": filename,
        "citation": f"[EMAIL: {email_id}]" if email_id else f"[ATTACHMENT: {filename}]",
        "metadata": {
            "email_id": email_id,
            "email_subject": parent_email.get("subject") if parent_email else None,
            "sender": parent_email.get("sender") if parent_email else None,
            "timestamp": parent_email.get("timestamp_utc") if parent_email else None,
        },
        "content": content,
    }


@router.get("/slack/{message_id}")
def get_slack_detail(message_id: str):
    msg_map, ch_map, user_map, all_messages = _load_slack_data()
    msg = msg_map.get(message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Slack message not found")

    channel = ch_map.get(msg.get("channel_id"), {})
    user = user_map.get(msg.get("user_id"), {})
    thread_ts = msg.get("thread_ts")
    channel_id = msg.get("channel_id")

    thread_context = []
    if thread_ts:
        for m in all_messages:
            if m.get("channel_id") == channel_id and m.get("thread_ts") == thread_ts:
                u = user_map.get(m.get("user_id"), {})
                thread_context.append({
                    "message_id": m["message_id"],
                    "user_name": u.get("name", m.get("user_id")),
                    "timestamp": m.get("timestamp_utc"),
                    "text": m.get("text", ""),
                })

    return {
        "source_type": "slack",
        "source_id": message_id,
        "citation": f"[SLACK: {message_id}]",
        "metadata": {
            "message_id": message_id,
            "channel_id": channel_id,
            "channel_name": channel.get("channel_name") or msg.get("channel_name"),
            "channel_topic": channel.get("topic"),
            "user_id": msg.get("user_id"),
            "user_name": user.get("name", msg.get("user_id")),
            "role": user.get("role"),
            "department": user.get("department"),
            "emp_id": msg.get("emp_id"),
            "timestamp": msg.get("timestamp_utc"),
            "thread_ts": thread_ts,
        },
        "content": msg.get("text", ""),
        "thread": thread_context,
    }


@router.get("/log/{record_id:path}")
def get_log_detail(record_id: str, context_lines: int = Query(5, ge=0, le=25)):
    if ":" not in record_id:
        raise HTTPException(status_code=400, detail="Expected log format <filename>:<line_number>")

    filename, line_str = record_id.rsplit(":", 1)
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid log filename")

    try:
        target_line = int(line_str)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid line number") from exc

    if target_line < 1:
        raise HTTPException(status_code=400, detail="Line number must be >= 1")

    file_path = (_RESOLVED_LOGS / filename).resolve()
    if not file_path.is_relative_to(_RESOLVED_LOGS) or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Log file not found")

    start_line = max(1, target_line - context_lines)
    end_line = target_line + context_lines
    matched_line = None
    surrounding = []

    with file_path.open("r", encoding="utf-8", errors="replace") as handle:
        for idx, line in enumerate(handle, start=1):
            if idx < start_line:
                continue
            if idx > end_line:
                break
            text = line.rstrip("\r\n")
            if idx == target_line:
                matched_line = text
            surrounding.append({
                "line_number": idx,
                "text": text,
                "is_target": idx == target_line,
            })

    if matched_line is None:
        raise HTTPException(status_code=404, detail="Log line not found")

    return {
        "source_type": "log",
        "source_id": record_id,
        "filename": filename,
        "citation": f"[LOG: {record_id}]",
        "metadata": {
            "source_file": filename,
            "line_number": target_line,
        },
        "content": matched_line,
        "context": surrounding,
    }


@router.get("/document/{filename}")
@router.get("/pdf/{filename}")
def get_document_detail(
    filename: str,
    page: int | None = Query(None, ge=1),
    section: str | None = Query(None),
):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    file_path = (_RESOLVED_DOCS / filename).resolve()
    if not file_path.is_relative_to(_RESOLVED_DOCS) or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Document not found")

    ext = file_path.suffix.lower()
    if ext == ".pdf":
        pages = extract_pdf_pages(file_path)
        if page is not None:
            matched = [p for p in pages if p["metadata"].get("page_number") == page]
            if not matched:
                raise HTTPException(status_code=404, detail="PDF page not found")
            return {
                "source_type": "pdf",
                "source_id": f"{filename}#p{page}",
                "filename": filename,
                "citation": f"[DOC: {filename}#p{page}]",
                "pdf_url": f"/api/documents/{filename}#page={page}",
                "metadata": matched[0]["metadata"],
                "content": matched[0]["text"],
            }
        return {
            "source_type": "pdf",
            "source_id": filename,
            "filename": filename,
            "citation": f"[DOC: {filename}]",
            "pdf_url": f"/api/documents/{filename}",
            "metadata": {"source_file": filename, "total_pages": len(pages)},
            "content": "\n\n".join(
                f"--- Page {p['metadata']['page_number']} ---\n{p['text']}" for p in pages
            ),
        }

    if ext in {".docx", ".md", ".txt"}:
        sections = extract_document(file_path)
        if section:
            matched = [s for s in sections if s["metadata"].get("section") == section]
            if matched:
                return {
                    "source_type": "document",
                    "source_id": f"{filename}#{section}",
                    "filename": filename,
                    "citation": matched[0]["metadata"]["citation"],
                    "metadata": matched[0]["metadata"],
                    "content": matched[0]["text"],
                }
        return {
            "source_type": "document",
            "source_id": filename,
            "filename": filename,
            "citation": f"[DOC: {filename}]",
            "metadata": {"source_file": filename, "sections": len(sections)},
            "content": "\n\n".join(s["text"] for s in sections),
        }

    raise HTTPException(status_code=400, detail="Unsupported document type")


@router.get("/sql/{record_ref}")
def get_sql_detail(record_ref: str):
    if ":" not in record_ref:
        raise HTTPException(status_code=400, detail="Expected SQL reference <table>:<primary_key>")

    table, pk_val = record_ref.split(":", 1)

    conn = get_connection()
    try:
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        if table not in tables:
            raise HTTPException(status_code=404, detail="Table not found")

        cols = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
        pk_cols = [c[1] for c in cols if c[5]]
        if not pk_cols:
            raise HTTPException(status_code=400, detail="Table has no primary key")
        pk_col = pk_cols[0]
    finally:
        conn.close()

    res = execute_readonly_query(
        f'SELECT * FROM "{table}" WHERE "{pk_col}" = ?',
        (pk_val,),
    )
    if not res["rows"]:
        raise HTTPException(status_code=404, detail="SQL record not found")

    return {
        "source_type": "sql",
        "source_id": record_ref,
        "citation": f"[SQL: {record_ref}]",
        "metadata": {"table": table, "primary_key_column": pk_col, "primary_key": pk_val},
        "record": res["rows"][0],
        "content": json.dumps(res["rows"][0], indent=2, ensure_ascii=False),
    }
