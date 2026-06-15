from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from email.header import decode_header, make_header
from email.message import Message
from email.utils import parsedate_to_datetime

from src.classifier import classify, detect_outcome
from src.platforms import (
    company_from_display_name,
    company_from_sender,
    platform_from_sender,
)
from src.record import ApplicationRecord, with_review_flag


@dataclass(frozen=True)
class Outcome:
    """A follow-up result (Rejected/Interview/Offer) to match onto an existing row."""

    company: str
    role: str
    status: str
    date_applied: str

# True job boards: the sender display name is the board, not the employer, so we
# never use it as the company. ATS platforms (Workday/Greenhouse/Lever/Ashby) are
# NOT here, because their senders are like "Alight Workday" -> company "Alight".
_JOB_BOARDS = {"LinkedIn", "Indeed", "Naukri", "Wellfound"}

_COMPANY = r"[A-Z0-9][\w&.,'\- ]+?"
# Role: starts alnum, no sentence punctuation, bounded length — so prose bodies
# ("...applying to join X and are excited that...") can't be captured as a role.
_ROLE = r"[A-Z0-9][^.!?\n]{1,55}?"

# Generic "role at company" found in either subject or body.
ROLE_COMPANY_PATTERNS = [
    re.compile(
        r"appl(?:ied|ying|ication)\s+(?:to|for)\s+(?:the\s+)?"
        # role is bounded: no sentence punctuation, reasonable length — keeps prose
        # like "...applying to join X ... at the end of it" from matching.
        rf"(?P<role>[^.!?\n]{{2,60}}?)\s+(?:position\s+)?at\s+(?P<company>{_COMPANY})"
        r"(?:\s+(?:has|was|on)\b|[.!]|$)",
        re.I,
    ),
    re.compile(rf"your application was sent to\s+(?P<company>{_COMPANY})[.!]?$", re.I),
]

ROLE_ONLY_PATTERNS = [
    re.compile(rf"your application for\s+(?P<role>{_ROLE})\s+(?:was|has|is|on)\b", re.I),
    re.compile(rf"appl(?:ied|ying)\s+(?:to|for)\s+(?:the\s+)?(?P<role>{_ROLE})\s+(?:position\s+)?at\b", re.I),
    re.compile(rf"interest in the position\s+(?P<role>{_ROLE})\b", re.I),
]

URL_PATTERN = re.compile(r"https?://[^\s>\"')]+", re.I)

JOB_ID_PATTERNS = [
    re.compile(r"[?&](?:jk|gh_jid|currentjobid|jobid|job_id)=([\w-]+)", re.I),
    re.compile(r"/jobs?/(?:view/)?(\d{4,})", re.I),
    re.compile(r"-(\d{5,})(?=[/?#]|$)"),
]

SALARY_PATTERN = re.compile(
    r"(?:₹|rs\.?|inr|\$|usd|€|£)\s?\d[\d,]*"
    r"(?:\s?-\s?(?:₹|rs\.?|inr|\$|€|£)?\s?\d[\d,]*)?"
    r"(?:\s?(?:per|/|a)\s?(?:year|annum|month|hour|yr|mo|pa|week))?",
    re.I,
)


def _normalize(text: str) -> str:
    return " ".join((text or "").split())


def decoded_subject(msg: Message) -> str:
    raw = msg.get("Subject", "") or ""
    try:
        return str(make_header(decode_header(raw)))
    except (ValueError, LookupError):
        return raw


def _strip_html(html: str) -> str:
    html = re.sub(r"(?is)<(style|script)[^>]*>.*?</\1>", " ", html)
    return re.sub(r"<[^>]+>", " ", html)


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
            html_fallback = _strip_html(text)
    return html_fallback


def get_full_text(msg: Message) -> str:
    """All text parts (plain + stripped HTML) joined. Used for outcome detection,
    where senders like LinkedIn put only a stub in text/plain and the real message
    (e.g. 'we will not be moving forward') in the HTML part.
    """
    parts = msg.walk() if msg.is_multipart() else [msg]
    chunks = []
    for part in parts:
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        text = payload.decode(part.get_content_charset() or "utf-8", "replace")
        ctype = part.get_content_type()
        if ctype == "text/plain":
            chunks.append(text)
        elif ctype == "text/html":
            chunks.append(_strip_html(text))
    return "\n".join(chunks)


def parse_date_applied(msg: Message) -> str:
    raw = msg.get("Date")
    try:
        return parsedate_to_datetime(raw).date().isoformat()
    except (TypeError, ValueError):
        return date.today().isoformat()


def _extract_typed_subject(subject: str, kind: str) -> tuple[str, str, str]:
    """Return (role, company, job_id) from a recognised subject shape."""
    s = subject.strip()
    m = re.match(r"(?:indeed application|complete your application)\s*:\s*(.+)$", s, re.I)
    if m:
        return m.group(1).strip(), "", ""
    m = re.search(r"your recent job application for\s+(.+?)\s*-\s*([A-Za-z0-9]+)\s*$", s, re.I)
    if m:
        return m.group(1).strip(), "", m.group(2).strip()
    m = re.search(r"new message from\s+.+?\s*-\s*(.+?)\s*-\s*(.+)$", s, re.I)
    if m:
        return m.group(1).strip(), m.group(2).strip(), ""
    if kind == "message":
        m = re.match(r"(.+?)\s+@\s+(.+)$", s)
        if m:
            return m.group(1).strip(), m.group(2).strip(), ""
    m = re.search(r"application for\s+(.+?)\s+received", s, re.I)
    if m:
        return m.group(1).strip(), "", ""
    return "", "", ""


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


def parse_email(msg: Message) -> ApplicationRecord | None:
    """Parse a confirmation email into a record, or None if it is noise."""
    subject = decoded_subject(msg)
    sender = msg.get("From", "") or ""

    classification = classify(sender, subject)
    if classification is None:
        return None
    kind, status = classification

    body = get_body_text(msg)

    # 1. Precise "role at company" in the subject (e.g. "for Java Developer at Initech").
    role, company = extract_role_company(subject)
    job_id = ""
    # 2. Source-specific subject shapes (Indeed Application:, Complete:, recent job
    #    application, "Role @ Company", "Application for Role received").
    if not (role and company and job_id):
        t_role, t_company, t_job = _extract_typed_subject(subject, kind)
        role = role or t_role
        company = company or t_company
        job_id = job_id or t_job
    # 3. Body fallback for whatever is still missing.
    if not (role and company):
        b_role, b_company = extract_role_company(body)
        role = role or b_role
        company = company or b_company
    if not role:
        role = extract_role(subject) or extract_role(body)

    platform = platform_from_sender(sender)
    if not company and platform not in _JOB_BOARDS:
        # Company-style / ATS sender: the company is in the display name.
        company = company_from_display_name(sender) or company_from_sender(sender)

    url = extract_url(body)
    if not job_id:
        job_id = extract_job_id(url, body)

    record = ApplicationRecord(
        date_applied=parse_date_applied(msg),
        company=company.strip(),
        role=role.strip(),
        platform=platform,
        salary=extract_salary(body),
        job_id=job_id,
        job_url=url,
        status=status,
        source="Email",
    )
    return with_review_flag(record)


def parse_outcome(msg: Message) -> Outcome | None:
    """Detect a follow-up outcome email (rejection/interview/offer).

    Returns an Outcome with the company/role to match against an existing row, or
    None if the email is not an outcome. Company is required for matching, so an
    outcome with no derivable company still returns (it is dropped later at match
    time) — callers decide what to do with an empty company.
    """
    subject = decoded_subject(msg)
    sender = msg.get("From", "") or ""
    full_text = get_full_text(msg)

    status = detect_outcome(subject, full_text)
    if status is None:
        return None

    role, company = extract_role_company(subject)
    if not company:
        b_role, b_company = extract_role_company(full_text)
        role = role or b_role
        company = company or b_company

    platform = platform_from_sender(sender)
    if not company and platform not in _JOB_BOARDS:
        company = company_from_display_name(sender) or company_from_sender(sender)

    return Outcome(
        company=company.strip(),
        role=role.strip(),
        status=status,
        date_applied=parse_date_applied(msg),
    )
