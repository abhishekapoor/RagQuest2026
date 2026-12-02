
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

EMAILS_DIR = PROJECT_ROOT / "data" / "mwi_dataset" / "emails"
EMAILS_FILE = EMAILS_DIR / "emails.json"
ATTACHMENTS_DIR = EMAILS_DIR / "attachments"


def extract_emails():
    """Extract email records and their text attachments."""

    with open(EMAILS_FILE, "r", encoding="utf-8") as file:
        emails = json.load(file)

    documents = []

    for email in emails:

        email_id = email["email_id"]

        recipients = ", ".join(email.get("recipients", []))
        cc = ", ".join(email.get("cc", []))

        email_text = f"""
Email ID: {email_id}
Thread ID: {email.get('thread_id', '')}
Timestamp: {email.get('timestamp_utc', '')}
From: {email.get('sender', '')}
To: {recipients}
CC: {cc}
Subject: {email.get('subject', '')}

Email Body:
{email.get('body', '')}
"""

        documents.append({
            "text": email_text.strip(),
            "metadata": {
                "source_file": "emails.json",
                "source_type": "email",
                "record_id": email_id,
                "source_locator": email_id,
                "email_id": email_id,
                "thread_id": email.get("thread_id"),
                "sender": email.get("sender"),
                "subject": email.get("subject"),
                "timestamp": email.get("timestamp_utc"),
                "citation": f"[EMAIL: {email_id}]",
                "chunk_index": 0
            }
        })

        # Extract attachments separately
        for attachment_name in email.get("attachments", []):

            attachment_path = ATTACHMENTS_DIR / attachment_name

            if not attachment_path.exists():
                print(f"Warning: Missing attachment: {attachment_path}")
                continue

            attachment_text = attachment_path.read_text(
                encoding="utf-8",
                errors="replace"
            ).strip()

            if not attachment_text:
                continue

            documents.append({
                "text": f"""
Attachment: {attachment_name}
Parent Email ID: {email_id}
Email Subject: {email.get('subject', '')}

Attachment Content:
{attachment_text}
""".strip(),
                "metadata": {
                    "source_file": attachment_name,
                    "source_type": "email_attachment",
                    "record_id": f"{email_id}:{attachment_name}",
                    "source_locator": f"{email_id}:{attachment_name}",
                    "email_id": email_id,
                    "email_subject": email.get("subject"),
                    "citation": f"[EMAIL: {email_id}]",
                    "chunk_index": 0
                }
            })

    print(f"Extracted {len(emails)} emails.")
    print(f"Total records including attachments: {len(documents)}")

    return documents


if __name__ == "__main__":
    extracted = extract_emails()
    print("\nSample extracted record:")
    print(extracted[0]["text"][:1000])
