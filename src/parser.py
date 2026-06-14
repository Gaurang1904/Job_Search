from __future__ import annotations

import re
from datetime import date
from email.message import Message
from email.utils import parsedate_to_datetime

from src.platforms import company_from_sender, platform_from_sender
from src.record import ApplicationRecord, with_review_flag

_COMPANY = r"[A-Z0-9][\w&.,'\- ]+?"
_ROLE = r"[A-Z0-9][\w&.,'\-/ ]+?"

ROLE_COMPANY_PATTERNS = [
    re.compile(
        r"appl(?:ied|ying|ication)\s+(?:to|for)\s+(?:the\s+)?"
        rf"(?P<role>.+?)\s+at\s+(?P<company>{_COMPANY})"
        r"(?:\s+(?:has|was|on)\b|[.!]|$)",
        re.I,
    ),
    re.compile(rf"your application was sent to\s+(?P<company>{_COMPANY})[.!]?$", re.I),
]

ROLE_ONLY_PATTERNS = [
    re.compile(rf"your application for\s+(?P<role>{_ROLE})\s+(?:was|has|is|on)\b", re.I),
    re.compile(rf"appl(?:ied|ying)\s+(?:to|for)\s+(?:the\s+)?(?P<role>{_ROLE})\s+at\b", re.I),
]

URL_PATTERN = re.compile(r"https?://[^\s>\"')]+", re.I)

JOB_ID_PATTERNS = [
    re.compile(r"[?&](?:jk|gh_jid|currentjobid|jobid|job_id)=([\w-]+)", re.I),
    re.compile(r"/jobs?/(?:view/)?(\d{4,})", re.I),
    re.compile(r"-(\d{5,})(?=[/?#]|$)"),
]

SALARY_PATTERN = re.compile(
    r"(?:₹|rs\.?|inr|\$|usd|€|£)\s?\d[\d,]*"
    r"(?:\s?-\s?(?:₹|rs\.?|\$|€|£)?\s?\d[\d,]*)?"
    r"(?:\s?(?:per|/)\s?(?:year|annum|month|hour|yr|mo|pa))?",
    re.I,
)


def _normalize(text: str) -> str:
    return " ".join((text or "").split())


def get_body_text(msg: Message) -> str:
    parts = msg.walk() if msg.is_multipart() else [msg]
    html_fallback = ""
    for part in parts:
        ctype = part.get_content_type()
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        text = payload.decode(part.get_content_charset() or "utf-8", "replace")
        if ctype == "text/plain":
            return text
        if ctype == "text/html" and not html_fallback:
            html_fallback = re.sub(r"<[^>]+>", " ", text)
    return html_fallback


def parse_date_applied(msg: Message) -> str:
    raw = msg.get("Date")
    try:
        return parsedate_to_datetime(raw).date().isoformat()
    except (TypeError, ValueError):
        return date.today().isoformat()


def extract_role_company(text: str) -> tuple[str, str]:
    norm = _normalize(text)
    for pattern in ROLE_COMPANY_PATTERNS:
        match = pattern.search(norm)
        if match:
            data = match.groupdict()
            return (data.get("role") or "").strip(), (data.get("company") or "").strip()
    return "", ""


def extract_role(text: str) -> str:
    norm = _normalize(text)
    for pattern in ROLE_ONLY_PATTERNS:
        match = pattern.search(norm)
        if match:
            return match.group("role").strip()
    return ""


def extract_url(body: str) -> str:
    match = URL_PATTERN.search(body or "")
    return match.group(0).rstrip(".,)") if match else ""


def extract_job_id(url: str, body: str) -> str:
    for source in (url, body):
        for pattern in JOB_ID_PATTERNS:
            match = pattern.search(source or "")
            if match:
                return match.group(1)
    return ""


def extract_salary(body: str) -> str:
    match = SALARY_PATTERN.search(body or "")
    return match.group(0).strip() if match else ""


def parse_email(msg: Message) -> ApplicationRecord:
    subject = msg.get("Subject", "") or ""
    sender = msg.get("From", "") or ""
    body = get_body_text(msg)

    role, company = extract_role_company(subject)
    if not (role and company):
        b_role, b_company = extract_role_company(body)
        role = role or b_role
        company = company or b_company
    if not role:
        role = extract_role(subject) or extract_role(body)

    platform = platform_from_sender(sender)
    if not company:
        company = company_from_sender(sender)

    url = extract_url(body)
    record = ApplicationRecord(
        date_applied=parse_date_applied(msg),
        company=company.strip(),
        role=role.strip(),
        platform=platform,
        salary=extract_salary(body),
        job_id=extract_job_id(url, body),
        job_url=url,
        source="Email",
    )
    return with_review_flag(record)
