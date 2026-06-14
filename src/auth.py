from __future__ import annotations

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
]


def _load_credentials(credentials_path: str, token_path: str) -> Credentials:
    creds = None
    if Path(token_path).exists():
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        if not Path(credentials_path).exists():
            raise FileNotFoundError(
                f"Missing {credentials_path}. Download the OAuth client from "
                "Google Cloud Console and place it there. See README."
            )
        flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
        creds = flow.run_local_server(port=0)
    Path(token_path).write_text(creds.to_json(), encoding="utf-8")
    return creds


def build_services(config: dict):
    creds = _load_credentials(config["credentials_path"], config["token_path"])
    gmail = build("gmail", "v1", credentials=creds, cache_discovery=False)
    sheets = build("sheets", "v4", credentials=creds, cache_discovery=False)
    return gmail, sheets


if __name__ == "__main__":
    from src.config import load_config

    build_services(load_config())
    print("Auth OK - token.json created.")
