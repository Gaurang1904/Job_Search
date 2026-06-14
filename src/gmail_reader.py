from __future__ import annotations

import base64
import email
from email.message import Message


def fetch_messages(gmail, query: str, max_results: int = 50) -> list[Message]:
    listing = (
        gmail.users()
        .messages()
        .list(userId="me", q=query, maxResults=max_results)
        .execute()
    )
    messages = []
    for meta in listing.get("messages", []):
        raw = (
            gmail.users()
            .messages()
            .get(userId="me", id=meta["id"], format="raw")
            .execute()
        )
        data = base64.urlsafe_b64decode(raw["raw"].encode("ascii"))
        messages.append(email.message_from_bytes(data))
    return messages
