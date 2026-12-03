import csv
import json
import re

from app.config import LOGS_DIR, logger

_TIMESTAMP_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)\b")
_TAG_RE = re.compile(r"\[([A-Z_]+)\]")
_KV_RE = re.compile(r"\b(emp_id|actor|creator_id|target|status|action|event|txn_id)=([^\s]+)")


def _parse_text_log_fields(line: str) -> dict:
    fields = {}
    ts_match = _TIMESTAMP_RE.match(line)
    if ts_match:
        fields["timestamp"] = ts_match.group(1)
    tag_match = _TAG_RE.search(line)
    if tag_match:
        fields["event_type"] = tag_match.group(1)
    for key, val in _KV_RE.findall(line):
        if key in ("emp_id", "actor") and "actor" not in fields:
            fields["actor"] = val
        elif key in ("creator_id", "target") and "creator_id" not in fields:
            fields["creator_id"] = val
        elif key == "status":
            fields["status"] = val
        elif key in ("action", "event") and "event_type" not in fields:
            fields["event_type"] = val
        elif key == "txn_id":
            fields["transaction_id"] = val
    return fields


def extract_text_log(file_path):
    """Extract plain-text log entries with line numbers and parsed metadata."""
    documents = []
    with open(file_path, "r", encoding="utf-8", errors="replace") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue

            parsed = _parse_text_log_fields(line)
            documents.append({
                "text": line,
                "metadata": {
                    "source_file": file_path.name,
                    "source_type": "log",
                    "record_id": f"{file_path.name}:{line_number}",
                    "source_locator": f"{file_path.name}:{line_number}",
                    "line_number": line_number,
                    **parsed,
                    "citation": f"[LOG: {file_path.name}:{line_number}]",
                    "chunk_index": 0,
                },
            })
    return documents


def extract_json_log(file_path):
    """Extract newline-delimited JSON audit events."""
    documents = []
    with open(file_path, "r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                logger.warning("Invalid JSON in %s, line %d", file_path.name, line_number)
                continue

            searchable_text = "\n".join(
                f"{key}: {value}" for key, value in event.items()
            )
            documents.append({
                "text": searchable_text,
                "metadata": {
                    "source_file": file_path.name,
                    "source_type": "log",
                    "record_id": f"{file_path.name}:{line_number}",
                    "source_locator": f"{file_path.name}:{line_number}",
                    "line_number": line_number,
                    "timestamp": event.get("timestamp_utc"),
                    "status": event.get("status"),
                    "action": event.get("action"),
                    "citation": f"[LOG: {file_path.name}:{line_number}]",
                    "chunk_index": 0,
                },
            })
    return documents


def extract_csv_log(file_path):
    """Extract CSV rows as individual searchable events."""
    documents = []
    with open(file_path, "r", encoding="utf-8", errors="replace", newline="") as file:
        reader = csv.DictReader(file)
        for row_number, row in enumerate(reader, start=2):
            searchable_text = "\n".join(
                f"{key}: {value}"
                for key, value in row.items()
                if value is not None and value != ""
            )
            documents.append({
                "text": searchable_text,
                "metadata": {
                    "source_file": file_path.name,
                    "source_type": "log",
                    "record_id": f"{file_path.name}:{row_number}",
                    "source_locator": f"{file_path.name}:{row_number}",
                    "line_number": row_number,
                    "timestamp": row.get("timestamp_utc"),
                    "status": row.get("status"),
                    "event_type": row.get("event_type") or row.get("item_type"),
                    "transaction_id": row.get("txn_id"),
                    "creator_id": row.get("creator_id"),
                    "citation": f"[LOG: {file_path.name}:{row_number}]",
                    "chunk_index": 0,
                },
            })
    return documents


def extract_all_logs():
    documents = []
    for file_path in sorted(LOGS_DIR.iterdir()):
        if not file_path.is_file():
            continue

        extension = file_path.suffix.lower()
        logger.info("Processing log file: %s", file_path.name)

        if extension == ".log":
            extracted = extract_text_log(file_path)
        elif extension == ".json":
            extracted = extract_json_log(file_path)
        elif extension == ".csv":
            extracted = extract_csv_log(file_path)
        else:
            logger.info("Skipping unsupported log file: %s", file_path.name)
            continue

        logger.info("Extracted %d records from %s", len(extracted), file_path.name)
        documents.extend(extracted)

    logger.info("Total log records extracted: %d", len(documents))
    return documents
