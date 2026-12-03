import json

from app.config import SLACK_DIR, logger


def load_json(filename):
    path = SLACK_DIR / filename
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def extract_slack_messages():
    messages = load_json("messages.json")
    channels = load_json("channels.json")
    users = load_json("users.json")

    channel_map = {channel["channel_id"]: channel for channel in channels}
    user_map = {user["user_id"]: user for user in users}

    documents = []

    for message in messages:
        message_id = message["message_id"]
        channel = channel_map.get(message.get("channel_id"), {})
        user = user_map.get(message.get("user_id"), {})

        channel_name = channel.get("channel_name") or message.get("channel_name", "")
        user_name = user.get("name", message.get("user_id", "Unknown"))
        user_role = user.get("role", "")
        department = user.get("department", "")

        message_text = f"""
Slack Message ID: {message_id}

Channel: {channel_name}
Channel Topic: {channel.get('topic', '')}
Channel Purpose: {channel.get('purpose', '')}

Sender: {user_name}
User ID: {message.get('user_id', '')}
Employee ID: {message.get('emp_id', '')}
Role: {user_role}
Department: {department}

Timestamp: {message.get('timestamp_utc', '')}
Thread Timestamp: {message.get('thread_ts', '')}
Is Thread Reply: {message.get('is_thread_reply', False)}

Message:
{message.get('text', '')}
"""

        documents.append({
            "text": message_text.strip(),
            "metadata": {
                "source_file": "messages.json",
                "source_type": "slack",
                "record_id": message_id,
                "source_locator": message_id,
                "message_id": message_id,
                "channel_id": message.get("channel_id"),
                "channel_name": channel_name,
                "user_id": message.get("user_id"),
                "user_name": user_name,
                "emp_id": message.get("emp_id"),
                "department": department,
                "timestamp": message.get("timestamp_utc"),
                "thread_ts": message.get("thread_ts"),
                "is_thread_reply": message.get("is_thread_reply", False),
                "citation": f"[SLACK: {message_id}]",
                "chunk_index": 0,
            },
        })

    logger.info("Total Slack messages extracted: %d", len(documents))
    return documents
