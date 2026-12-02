
import csv
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

LOGS_DIR = PROJECT_ROOT / "data" / "mwi_dataset" / "logs"


def extract_text_log(file_path):
    """Extract plain-text log entries with line numbers."""

    documents = []

    with open(file_path, "r", encoding="utf-8", errors="replace") as file:

        for line_number, line in enumerate(file, start=1):

            line = line.strip()

            if not line:
                continue

            documents.append({
                "text": line,
                "metadata": {
                    "source_file": file_path.name,
                    "source_type": "log",
                    "record_id": f"{file_path.name}:{line_number}",
                    "source_locator": f"{file_path.name}:{line_number}",
                    "line_number": line_number,
                    "citation": f"[LOG: {file_path.name}:{line_number}]",
                    "chunk_index": 0
                }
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
                print(
                    f"Warning: Invalid JSON in "
                    f"{file_path.name}, line {line_number}"
                )
                continue

            searchable_text = "\n".join(
                f"{key}: {value}"
                for key, value in event.items()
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
                    "citation": (
                        f"[LOG: {file_path.name}:{line_number}]"
                    ),
                    "chunk_index": 0
                }
            })

    return documents


def extract_csv_log(file_path):
    """Extract CSV rows as individual searchable events."""

    documents = []

    with open(
        file_path,
        "r",
        encoding="utf-8",
        errors="replace",
        newline=""
    ) as file:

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
                    "event_type": row.get("event_type"),
                    "transaction_id": row.get("txn_id"),
                    "citation": (
                        f"[LOG: {file_path.name}:{row_number}]"
                    ),
                    "chunk_index": 0
                }
            })

    return documents


def extract_all_logs():

    documents = []

    for file_path in sorted(LOGS_DIR.iterdir()):

        if not file_path.is_file():
            continue

        extension = file_path.suffix.lower()

        print(f"Processing: {file_path.name}")

        if extension == ".log":
            extracted = extract_text_log(file_path)

        elif extension == ".json":
            extracted = extract_json_log(file_path)

        elif extension == ".csv":
            extracted = extract_csv_log(file_path)

        else:
            print(f"Skipping unsupported file: {file_path.name}")
            continue

        print(f"Extracted {len(extracted)} records")

        documents.extend(extracted)

    print(f"\nTotal log records extracted: {len(documents)}")

    return documents


if __name__ == "__main__":

    extracted = extract_all_logs()

    if extracted:
        print("\nSample extracted record:")
        print(extracted[0]["text"])
        print("\nMetadata:")
        print(extracted[0]["metadata"])
