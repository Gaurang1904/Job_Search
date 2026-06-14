from __future__ import annotations

import base64
import email
from email.message import Message


def fetch_messages(gmail, query: str, max_results: int = 250) -> list[Message]:
    messages: list[Message] = []
    page_token = None
    while len(messages) < max_results:
        listing = (
            gmail.users()
            .messages()
            .list(userId="me", q=query, maxResults=100, pageToken=page_token)
            .execute()
        )
        for meta in listing.get("messages", []):
            raw = (
                gmail.users()
                .messages()
                .get(userId="me", id=meta["id"], format="raw")
                .execute()
            )
            data = base64.urlsafe_b64decode(raw["raw"].encode("ascii"))
            messages.append(email.message_from_bytes(data))
        page_token = listing.get("nextPageToken")
        if not page_token:
            break
    return messages
