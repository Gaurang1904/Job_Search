# Job Application Tracker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Automatically capture job-application confirmation emails from Gmail into a Google Sheet (source of truth) mirrored to a local `applications.xlsx`, with a manual CLI logger as backup and a `⚠ check` review flag so nothing is lost.

**Architecture:** A Python pipeline. Pure modules (record, platforms, parser, config, excel_export, dedupe) are unit-tested with TDD. I/O adapters (Gmail, Google Sheets via a thin `GoogleSheet` repository) are tested with in-memory fakes. Two entry points: `capture.py` (scheduled, every 6 hours via Windows Task Scheduler) and `log.py` (manual). Records are immutable dataclasses; capture only appends, never overwrites user edits.

**Tech Stack:** Python 3.12, `google-api-python-client` + `google-auth-oauthlib` (Gmail readonly + Sheets), `openpyxl` (xlsx), `PyYAML` (config), `pytest` (tests).

---

## File Structure

```
JOBSYSTEM/
├── config.yaml            # user settings (committed, no secrets)
├── credentials.json       # Google OAuth client (gitignored, user-provided)
├── token.json             # cached token (gitignored, auto-created)
├── requirements.txt
├── pytest.ini
├── .gitignore
├── README.md
├── src/
│   ├── __init__.py
│   ├── record.py          # ApplicationRecord dataclass, COLUMNS, dedupe key, review flag
│   ├── platforms.py       # sender-domain → platform / company
│   ├── parser.py          # tiered extraction: email → ApplicationRecord
│   ├── config.py          # load config.yaml, resolve paths relative to project root
│   ├── excel_export.py    # write 2D values → applications.xlsx
│   ├── sheet_writer.py    # filter_new, row_to_key, sync, GoogleSheet adapter
│   ├── gmail_reader.py    # fetch_messages from Gmail API
│   ├── auth.py            # Google OAuth → gmail + sheets services
│   ├── capture.py         # ENTRY POINT: scheduled pipeline
│   └── log.py             # ENTRY POINT: manual CLI logger
└── tests/
    ├── conftest.py        # eml loader fixture, FakeSheet
    ├── fixtures/          # *.eml sample emails
    ├── test_record.py
    ├── test_platforms.py
    ├── test_parser.py
    ├── test_config.py
    ├── test_excel_export.py
    ├── test_sheet_writer.py
    ├── test_gmail_reader.py
    ├── test_capture.py
    └── test_log.py
```

---

## Task 0: Project Scaffolding

**Files:**
- Create: `.gitignore`, `requirements.txt`, `pytest.ini`, `config.yaml`, `src/__init__.py`, `tests/__init__.py` (none), `tests/fixtures/` (dir)

- [ ] **Step 1: Initialize git**

Run from project root:
```bash
git init
git branch -M main
```

- [ ] **Step 2: Create a virtual environment and activate it**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

- [ ] **Step 3: Create `requirements.txt`**

```
google-api-python-client==2.137.0
google-auth-oauthlib==1.2.1
google-auth==2.32.0
openpyxl==3.1.5
PyYAML==6.0.2
pytest==8.3.2
```

- [ ] **Step 4: Install dependencies**

```powershell
pip install -r requirements.txt
```
Expected: all install without error.

- [ ] **Step 5: Create `.gitignore`**

```
__pycache__/
*.pyc
.venv/
venv/
credentials.json
token.json
applications.xlsx
config.local.yaml
.pytest_cache/
```

- [ ] **Step 6: Create `pytest.ini`**

```ini
[pytest]
pythonpath = .
testpaths = tests
```

- [ ] **Step 7: Create `config.yaml`**

```yaml
# Google Sheet to write to. Paste the ID from the sheet URL:
# https://docs.google.com/spreadsheets/d/<THIS_PART>/edit
sheet_id: ""
worksheet_name: "Applications"

# Local Excel mirror (relative to project root)
xlsx_path: "applications.xlsx"

# Google OAuth files (relative to project root)
credentials_path: "credentials.json"
token_path: "token.json"

# How far back each run searches Gmail. 2 days gives safe overlap for a 6h cadence.
lookback_days: 2
```

- [ ] **Step 8: Create `src/__init__.py`** (empty file)

```python
```

- [ ] **Step 9: Create the fixtures directory**

```powershell
New-Item -ItemType Directory -Force tests\fixtures | Out-Null
```

- [ ] **Step 10: Commit**

```bash
git add .gitignore requirements.txt pytest.ini config.yaml src/__init__.py
git commit -m "chore: scaffold project structure and dependencies"
```

---

## Task 1: ApplicationRecord (record.py)

**Files:**
- Create: `src/record.py`
- Test: `tests/test_record.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_record.py
from src.record import ApplicationRecord, COLUMNS, with_review_flag, REVIEW_FLAG


def test_to_row_matches_column_order():
    rec = ApplicationRecord(
        date_applied="2026-06-13", company="Acme", role="Engineer",
        platform="LinkedIn", salary="$100k", job_id="123",
        job_url="http://x", status="Applied", source="Email",
    )
    assert rec.to_row() == [
        "2026-06-13", "Acme", "Engineer", "LinkedIn", "$100k",
        "123", "http://x", "Applied", "Email", "", "",
    ]
    assert len(rec.to_row()) == len(COLUMNS)


def test_dedupe_key_prefers_job_id():
    rec = ApplicationRecord(date_applied="2026-06-13", company="Acme", role="Eng", job_id="J9")
    assert rec.dedupe_key() == "id:j9"


def test_dedupe_key_falls_back_to_company_role_date():
    rec = ApplicationRecord(date_applied="2026-06-13", company="Acme", role="Eng")
    assert rec.dedupe_key() == "crd:acme|eng|2026-06-13"


def test_with_review_flag_set_when_company_or_role_missing():
    no_role = with_review_flag(ApplicationRecord(date_applied="2026-06-13", company="Acme"))
    no_company = with_review_flag(ApplicationRecord(date_applied="2026-06-13", role="Eng"))
    assert no_role.review == REVIEW_FLAG
    assert no_company.review == REVIEW_FLAG


def test_with_review_flag_blank_when_complete():
    full = with_review_flag(ApplicationRecord(date_applied="2026-06-13", company="Acme", role="Eng"))
    assert full.review == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_record.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.record'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/record.py
from __future__ import annotations

from dataclasses import dataclass, replace

COLUMNS = [
    "Date Applied", "Company", "Role", "Platform", "Salary",
    "Job ID", "Job URL", "Status", "Source", "Review?", "Notes",
]

REVIEW_FLAG = "⚠ check"  # "⚠ check"


@dataclass(frozen=True)
class ApplicationRecord:
    date_applied: str
    company: str = ""
    role: str = ""
    platform: str = ""
    salary: str = ""
    job_id: str = ""
    job_url: str = ""
    status: str = "Applied"
    source: str = "Email"
    review: str = ""
    notes: str = ""

    def to_row(self) -> list[str]:
        return [
            self.date_applied, self.company, self.role, self.platform,
            self.salary, self.job_id, self.job_url, self.status,
            self.source, self.review, self.notes,
        ]

    def dedupe_key(self) -> str:
        if self.job_id.strip():
            return f"id:{self.job_id.strip().lower()}"
        return (
            f"crd:{self.company.strip().lower()}|"
            f"{self.role.strip().lower()}|{self.date_applied.strip()}"
        )

    def needs_review(self) -> bool:
        return not self.company.strip() or not self.role.strip()


def with_review_flag(record: ApplicationRecord) -> ApplicationRecord:
    return replace(record, review=REVIEW_FLAG if record.needs_review() else "")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_record.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add src/record.py tests/test_record.py
git commit -m "feat: add ApplicationRecord with dedupe key and review flag"
```

---

## Task 2: Platform & Company from Sender (platforms.py)

**Files:**
- Create: `src/platforms.py`
- Test: `tests/test_platforms.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_platforms.py
from src.platforms import extract_domain, platform_from_sender, company_from_sender


def test_extract_domain():
    assert extract_domain("LinkedIn <jobs-noreply@linkedin.com>") == "linkedin.com"
    assert extract_domain("noreply@indeed.com") == "indeed.com"
    assert extract_domain("no address here") == ""


def test_platform_from_known_domains():
    assert platform_from_sender("x@linkedin.com") == "LinkedIn"
    assert platform_from_sender("x@indeed.com") == "Indeed"
    assert platform_from_sender("x@naukri.com") == "Naukri"
    assert platform_from_sender("Wellfound <team@hi.wellfound.com>") == "Wellfound"
    assert platform_from_sender("x@myworkday.com") == "Workday"


def test_platform_unknown_domain_returns_empty():
    assert platform_from_sender("careers@stripe.com") == ""


def test_company_from_sender_for_company_domain():
    assert company_from_sender("Stripe Careers <careers@stripe.com>") == "Stripe"
    assert company_from_sender("jobs@google.com") == "Google"


def test_company_from_sender_empty_for_known_platform():
    assert company_from_sender("noreply@myworkday.com") == ""
    assert company_from_sender("x@linkedin.com") == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_platforms.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.platforms'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/platforms.py
from __future__ import annotations

import re

_SENDER_RE = re.compile(r"[\w.+-]+@([\w.-]+)")

PLATFORM_DOMAINS = {
    "linkedin.com": "LinkedIn",
    "indeed.com": "Indeed",
    "naukri.com": "Naukri",
    "wellfound.com": "Wellfound",
    "angel.co": "Wellfound",
    "greenhouse.io": "Greenhouse",
    "lever.co": "Lever",
    "ashbyhq.com": "Ashby",
    "myworkday.com": "Workday",
    "workday.com": "Workday",
}

_GENERIC_SUBDOMAINS = {
    "careers", "career", "jobs", "job", "mail", "mailer", "email",
    "no-reply", "noreply", "apply", "talent", "recruiting", "hr",
    "notifications", "notification", "hi", "team", "info",
}


def extract_domain(sender: str) -> str:
    match = _SENDER_RE.search(sender or "")
    return match.group(1).lower() if match else ""


def platform_from_sender(sender: str) -> str:
    domain = extract_domain(sender)
    for known, name in PLATFORM_DOMAINS.items():
        if domain == known or domain.endswith("." + known):
            return name
    return ""


def company_from_sender(sender: str) -> str:
    domain = extract_domain(sender)
    if not domain or platform_from_sender(sender):
        return ""
    labels = domain.split(".")
    while len(labels) > 2 and labels[0] in _GENERIC_SUBDOMAINS:
        labels = labels[1:]
    core = labels[0] if len(labels) >= 2 else domain
    return core.replace("-", " ").title()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_platforms.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Commit**

```bash
git add src/platforms.py tests/test_platforms.py
git commit -m "feat: map sender domain to platform and company"
```

---

## Task 3: Email Parser (parser.py)

**Files:**
- Create: `src/parser.py`
- Create fixtures: `tests/fixtures/linkedin_rich.eml`, `indeed_rich.eml`, `naukri_rich.eml`, `wellfound_rich.eml`, `workday_bare.eml`, `company_bare.eml`
- Create: `tests/conftest.py`
- Test: `tests/test_parser.py`

- [ ] **Step 1: Create the email fixtures**

`tests/fixtures/linkedin_rich.eml`:
```
From: LinkedIn <jobs-noreply@linkedin.com>
Subject: Your application was sent to Acme Corp
Date: Thu, 12 Jun 2026 09:15:00 +0000
Content-Type: text/plain; charset="utf-8"

Hi, your application for Senior Backend Engineer was sent to Acme Corp.
View the job: https://www.linkedin.com/jobs/view/3812345678/
```

`tests/fixtures/indeed_rich.eml`:
```
From: Indeed Apply <noreply@indeed.com>
Subject: Indeed Application: Data Analyst
Date: Fri, 13 Jun 2026 04:30:00 +0000
Content-Type: text/plain; charset="utf-8"

You applied to Data Analyst at Globex on Indeed.
https://www.indeed.com/viewjob?jk=abcdef1234567890
```

`tests/fixtures/naukri_rich.eml`:
```
From: Naukri <info@naukri.com>
Subject: Your application for Java Developer at Initech has been received
Date: Wed, 11 Jun 2026 06:00:00 +0000
Content-Type: text/plain; charset="utf-8"

Salary: Rs 8,00,000 - 12,00,000 per annum
View: https://www.naukri.com/job-listings-java-developer-initech-12345
```

`tests/fixtures/wellfound_rich.eml`:
```
From: Wellfound <team@hi.wellfound.com>
Subject: You applied to Product Designer at Hooli
Date: Tue, 10 Jun 2026 12:00:00 +0000
Content-Type: text/plain; charset="utf-8"

Thanks for applying! https://wellfound.com/jobs/987654-product-designer
```

`tests/fixtures/workday_bare.eml`:
```
From: Workday <noreply@myworkday.com>
Subject: Thank you for applying
Date: Mon, 09 Jun 2026 08:00:00 +0000
Content-Type: text/plain; charset="utf-8"

Thank you for your interest. We have received your application.
```

`tests/fixtures/company_bare.eml`:
```
From: Stripe Careers <careers@stripe.com>
Subject: Thank you for applying to Stripe
Date: Sun, 08 Jun 2026 15:45:00 +0000
Content-Type: text/plain; charset="utf-8"

Thanks for your interest in joining us. We received your application.
```

- [ ] **Step 2: Create `tests/conftest.py`**

```python
# tests/conftest.py
import email
import pathlib

import pytest

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def _load(name):
    with open(FIXTURES / name, "rb") as fh:
        return email.message_from_binary_file(fh)


@pytest.fixture
def eml():
    return _load


class FakeSheet:
    """In-memory stand-in for the GoogleSheet adapter."""

    def __init__(self, values=None):
        self.values = [list(r) for r in (values or [])]

    def get_all_values(self):
        return [list(r) for r in self.values]

    def append_rows(self, rows):
        for row in rows:
            self.values.append([str(c) for c in row])


@pytest.fixture
def fake_sheet():
    return FakeSheet
```

- [ ] **Step 3: Write the failing test**

```python
# tests/test_parser.py
from src.parser import parse_email
from src.record import REVIEW_FLAG


def test_linkedin_rich(eml):
    rec = parse_email(eml("linkedin_rich.eml"))
    assert rec.company == "Acme Corp"
    assert rec.role == "Senior Backend Engineer"
    assert rec.platform == "LinkedIn"
    assert rec.job_id == "3812345678"
    assert rec.date_applied == "2026-06-12"
    assert rec.source == "Email"
    assert rec.review == ""


def test_indeed_rich(eml):
    rec = parse_email(eml("indeed_rich.eml"))
    assert rec.company == "Globex"
    assert rec.role == "Data Analyst"
    assert rec.platform == "Indeed"
    assert rec.job_id == "abcdef1234567890"
    assert rec.review == ""


def test_naukri_rich(eml):
    rec = parse_email(eml("naukri_rich.eml"))
    assert rec.company == "Initech"
    assert rec.role == "Java Developer"
    assert rec.platform == "Naukri"
    assert rec.job_id == "12345"
    assert "8,00,000" in rec.salary


def test_wellfound_rich(eml):
    rec = parse_email(eml("wellfound_rich.eml"))
    assert rec.company == "Hooli"
    assert rec.role == "Product Designer"
    assert rec.platform == "Wellfound"
    assert rec.job_id == "987654"


def test_workday_bare_is_flagged(eml):
    rec = parse_email(eml("workday_bare.eml"))
    assert rec.platform == "Workday"
    assert rec.company == ""
    assert rec.role == ""
    assert rec.review == REVIEW_FLAG


def test_company_bare_gets_company_from_sender_and_is_flagged(eml):
    rec = parse_email(eml("company_bare.eml"))
    assert rec.company == "Stripe"
    assert rec.role == ""
    assert rec.review == REVIEW_FLAG  # role missing
```

- [ ] **Step 4: Run test to verify it fails**

Run: `pytest tests/test_parser.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.parser'`

- [ ] **Step 5: Write minimal implementation**

```python
# src/parser.py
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
```

- [ ] **Step 6: Run test to verify it passes**

Run: `pytest tests/test_parser.py -v`
Expected: PASS (6 passed)

- [ ] **Step 7: Commit**

```bash
git add src/parser.py tests/test_parser.py tests/conftest.py tests/fixtures
git commit -m "feat: add tiered email parser with eml fixtures"
```

---

## Task 4: Config Loader (config.py)

**Files:**
- Create: `src/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_config.py
import os

from src.config import load_config, PROJECT_ROOT


def test_defaults_present_when_no_file(tmp_path):
    cfg = load_config(tmp_path / "missing.yaml")
    assert cfg["worksheet_name"] == "Applications"
    assert cfg["lookback_days"] == 2


def test_user_values_override_defaults(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text('sheet_id: "ABC123"\nworksheet_name: "Jobs"\n', encoding="utf-8")
    cfg = load_config(path)
    assert cfg["sheet_id"] == "ABC123"
    assert cfg["worksheet_name"] == "Jobs"


def test_paths_resolved_to_absolute_under_project_root(tmp_path):
    cfg = load_config(tmp_path / "missing.yaml")
    assert os.path.isabs(cfg["xlsx_path"])
    assert str(PROJECT_ROOT) in cfg["xlsx_path"]
    assert cfg["xlsx_path"].endswith("applications.xlsx")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.config'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/config.py
from __future__ import annotations

from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DEFAULTS = {
    "sheet_id": "",
    "worksheet_name": "Applications",
    "xlsx_path": "applications.xlsx",
    "credentials_path": "credentials.json",
    "token_path": "token.json",
    "lookback_days": 2,
}

_PATH_KEYS = ("xlsx_path", "credentials_path", "token_path")


def _build_query(lookback_days: int) -> str:
    senders = (
        "from:linkedin.com OR from:indeed.com OR from:naukri.com OR "
        "from:wellfound.com OR from:greenhouse.io OR from:lever.co OR "
        "from:ashbyhq.com OR from:myworkday.com"
    )
    subjects = (
        'subject:applying OR subject:application OR '
        'subject:"thank you for applying"'
    )
    return f"newer_than:{lookback_days}d ({subjects} OR {senders})"


def load_config(path=None) -> dict:
    path = Path(path) if path else PROJECT_ROOT / "config.yaml"
    data = dict(DEFAULTS)
    if path.exists():
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        data.update({k: v for k, v in loaded.items() if v not in (None, "")})
    for key in _PATH_KEYS:
        data[key] = str((PROJECT_ROOT / data[key]).resolve())
    data["gmail_query"] = _build_query(int(data["lookback_days"]))
    return data
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add src/config.py tests/test_config.py
git commit -m "feat: add config loader with path resolution and gmail query"
```

---

## Task 5: Excel Export (excel_export.py)

**Files:**
- Create: `src/excel_export.py`
- Test: `tests/test_excel_export.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_excel_export.py
from openpyxl import load_workbook

from src.excel_export import write_xlsx


def test_write_xlsx_roundtrip(tmp_path):
    values = [
        ["Date Applied", "Company", "Role"],
        ["2026-06-13", "Acme", "Engineer"],
        ["2026-06-12", "Globex", "Analyst"],
    ]
    out = tmp_path / "applications.xlsx"
    write_xlsx(values, str(out))

    wb = load_workbook(out)
    ws = wb.active
    assert ws.title == "Applications"
    assert [c.value for c in ws[1]] == ["Date Applied", "Company", "Role"]
    assert [c.value for c in ws[2]] == ["2026-06-13", "Acme", "Engineer"]
    assert ws.max_row == 3


def test_write_xlsx_empty(tmp_path):
    out = tmp_path / "empty.xlsx"
    write_xlsx([], str(out))
    wb = load_workbook(out)
    assert wb.active.max_row == 1  # openpyxl keeps one empty row
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_excel_export.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.excel_export'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/excel_export.py
from __future__ import annotations

from openpyxl import Workbook


def write_xlsx(values, path: str, sheet_title: str = "Applications") -> None:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = sheet_title
    for row in values:
        worksheet.append(list(row))
    workbook.save(path)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_excel_export.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add src/excel_export.py tests/test_excel_export.py
git commit -m "feat: add xlsx export of sheet values"
```

---

## Task 6: Dedupe + Sheet Adapter (sheet_writer.py)

**Files:**
- Create: `src/sheet_writer.py`
- Test: `tests/test_sheet_writer.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_sheet_writer.py
from src.record import ApplicationRecord, COLUMNS
from src.sheet_writer import filter_new, row_to_key, sync


def _rec(**kw):
    kw.setdefault("date_applied", "2026-06-13")
    return ApplicationRecord(**kw)


def test_row_to_key_matches_record_key():
    rec = _rec(company="Acme", role="Eng", job_id="J1")
    header = COLUMNS
    row = rec.to_row()
    assert row_to_key(row) == rec.dedupe_key()
    assert header  # header unused here, sanity


def test_filter_new_drops_existing_and_intra_batch_dupes():
    existing = {"id:j1"}
    records = [
        _rec(company="Acme", role="Eng", job_id="J1"),   # already in sheet
        _rec(company="Globex", role="Analyst", job_id="J2"),
        _rec(company="Globex", role="Analyst", job_id="J2"),  # dup within batch
    ]
    new = filter_new(records, existing)
    assert [r.job_id for r in new] == ["J2"]


def test_sync_appends_header_then_new_rows(fake_sheet):
    sheet = fake_sheet()  # empty
    records = [_rec(company="Acme", role="Eng", job_id="J1")]
    new = sync(sheet, records)
    assert sheet.get_all_values()[0] == COLUMNS
    assert sheet.get_all_values()[1][1] == "Acme"
    assert len(new) == 1


def test_sync_skips_duplicates_against_existing_rows(fake_sheet):
    existing_row = _rec(company="Acme", role="Eng", job_id="J1").to_row()
    sheet = fake_sheet([COLUMNS, existing_row])
    new = sync(sheet, [_rec(company="Acme", role="Eng", job_id="J1")])
    assert new == []
    assert len(sheet.get_all_values()) == 2  # nothing appended
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_sheet_writer.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.sheet_writer'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/sheet_writer.py
from __future__ import annotations

from src.record import COLUMNS, ApplicationRecord

_JOB_ID_IDX = COLUMNS.index("Job ID")
_COMPANY_IDX = COLUMNS.index("Company")
_ROLE_IDX = COLUMNS.index("Role")
_DATE_IDX = COLUMNS.index("Date Applied")


def row_to_key(row) -> str:
    def cell(idx):
        return (row[idx] if idx < len(row) else "").strip()

    job_id = cell(_JOB_ID_IDX)
    if job_id:
        return f"id:{job_id.lower()}"
    return (
        f"crd:{cell(_COMPANY_IDX).lower()}|"
        f"{cell(_ROLE_IDX).lower()}|{cell(_DATE_IDX)}"
    )


def filter_new(records, existing_keys) -> list[ApplicationRecord]:
    seen = set(existing_keys)
    new = []
    for record in records:
        key = record.dedupe_key()
        if key in seen:
            continue
        seen.add(key)
        new.append(record)
    return new


def sync(sheet, records) -> list[ApplicationRecord]:
    values = sheet.get_all_values()
    if not values:
        sheet.append_rows([COLUMNS])
        existing_keys = set()
    else:
        existing_keys = {row_to_key(row) for row in values[1:]}
    new = filter_new(records, existing_keys)
    if new:
        sheet.append_rows([r.to_row() for r in new])
    return new


class GoogleSheet:
    """Thin repository over the Google Sheets API (no parsing logic here)."""

    def __init__(self, service, sheet_id: str, worksheet: str = "Applications"):
        self._service = service
        self._sheet_id = sheet_id
        self._worksheet = worksheet

    def get_all_values(self):
        resp = (
            self._service.spreadsheets()
            .values()
            .get(spreadsheetId=self._sheet_id, range=self._worksheet)
            .execute()
        )
        return resp.get("values", [])

    def append_rows(self, rows):
        self._service.spreadsheets().values().append(
            spreadsheetId=self._sheet_id,
            range=self._worksheet,
            valueInputOption="USER_ENTERED",
            insertDataOption="INSERT_ROWS",
            body={"values": [list(r) for r in rows]},
        ).execute()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_sheet_writer.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/sheet_writer.py tests/test_sheet_writer.py
git commit -m "feat: add dedupe sync and GoogleSheet adapter"
```

---

## Task 7: Gmail Reader (gmail_reader.py)

**Files:**
- Create: `src/gmail_reader.py`
- Test: `tests/test_gmail_reader.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_gmail_reader.py
import base64
import pathlib

from src.gmail_reader import fetch_messages

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


class _Execute:
    def __init__(self, value):
        self._value = value

    def execute(self):
        return self._value


class FakeMessages:
    def __init__(self, raw_by_id):
        self._raw_by_id = raw_by_id

    def list(self, userId, q, maxResults):
        return _Execute({"messages": [{"id": i} for i in self._raw_by_id]})

    def get(self, userId, id, format):
        return _Execute({"raw": self._raw_by_id[id]})


class FakeUsers:
    def __init__(self, raw_by_id):
        self._messages = FakeMessages(raw_by_id)

    def messages(self):
        return self._messages


class FakeGmail:
    def __init__(self, raw_by_id):
        self._users = FakeUsers(raw_by_id)

    def users(self):
        return self._users


def _raw(name):
    data = (FIXTURES / name).read_bytes()
    return base64.urlsafe_b64encode(data).decode("ascii")


def test_fetch_messages_decodes_raw_into_email_objects():
    gmail = FakeGmail({"m1": _raw("indeed_rich.eml")})
    messages = fetch_messages(gmail, "any query")
    assert len(messages) == 1
    assert messages[0].get("Subject") == "Indeed Application: Data Analyst"


def test_fetch_messages_handles_no_results():
    gmail = FakeGmail({})
    assert fetch_messages(gmail, "any query") == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_gmail_reader.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.gmail_reader'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/gmail_reader.py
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_gmail_reader.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add src/gmail_reader.py tests/test_gmail_reader.py
git commit -m "feat: fetch and decode Gmail messages"
```

---

## Task 8: Google Auth (auth.py)

**Files:**
- Create: `src/auth.py`

No unit test — this is OAuth/network glue, verified by a manual smoke test in Step 3.

- [ ] **Step 1: Write the implementation**

```python
# src/auth.py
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
```

- [ ] **Step 2: Verify it imports cleanly**

Run: `python -c "import src.auth; print('import ok')"`
Expected: `import ok`

- [ ] **Step 3: Manual smoke test (after Google Cloud setup in README is done)**

Run: `python -m src.auth`
Expected: a browser opens for consent; afterward prints `Auth OK - token.json created.` and `token.json` appears in the project root. (Skip until `credentials.json` exists — see README Task 11.)

- [ ] **Step 4: Commit**

```bash
git add src/auth.py
git commit -m "feat: add Google OAuth service builder"
```

---

## Task 9: Capture Pipeline (capture.py)

**Files:**
- Create: `src/capture.py`
- Test: `tests/test_capture.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_capture.py
import pathlib

from openpyxl import load_workbook

from src.capture import run
from src.record import COLUMNS

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def _messages(eml, names):
    return [eml(n) for n in names]


def test_run_parses_appends_and_exports(eml, fake_sheet, tmp_path):
    sheet = fake_sheet()
    xlsx = tmp_path / "applications.xlsx"
    messages = _messages(eml, ["indeed_rich.eml", "naukri_rich.eml"])

    new = run(messages, sheet, str(xlsx))

    assert len(new) == 2
    values = sheet.get_all_values()
    assert values[0] == COLUMNS
    assert {row[1] for row in values[1:]} == {"Globex", "Initech"}
    wb = load_workbook(xlsx)
    assert wb.active.max_row == 3  # header + 2


def test_run_is_idempotent(eml, fake_sheet, tmp_path):
    sheet = fake_sheet()
    xlsx = tmp_path / "applications.xlsx"
    messages = _messages(eml, ["indeed_rich.eml"])

    first = run(messages, sheet, str(xlsx))
    second = run(messages, sheet, str(xlsx))

    assert len(first) == 1
    assert second == []  # no duplicate added on second run
    assert len(sheet.get_all_values()) == 2  # header + 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_capture.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.capture'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/capture.py
from __future__ import annotations

import sys

from src.parser import parse_email
from src.excel_export import write_xlsx
from src.sheet_writer import sync


def run(messages, sheet, xlsx_path: str):
    records = [parse_email(msg) for msg in messages]
    new = sync(sheet, records)
    write_xlsx(sheet.get_all_values(), xlsx_path)
    return new


def main() -> int:
    from src.auth import build_services
    from src.config import load_config
    from src.gmail_reader import fetch_messages
    from src.sheet_writer import GoogleSheet

    config = load_config()
    if not config["sheet_id"]:
        print("ERROR: sheet_id is empty in config.yaml. See README.", file=sys.stderr)
        return 1
    try:
        gmail, sheets = build_services(config)
        messages = fetch_messages(gmail, config["gmail_query"])
        sheet = GoogleSheet(sheets, config["sheet_id"], config["worksheet_name"])
        new = run(messages, sheet, config["xlsx_path"])
    except Exception as exc:  # noqa: BLE001 - top-level guard for scheduled run
        print(f"ERROR during capture: {exc}", file=sys.stderr)
        return 1
    print(f"Capture complete. Added {len(new)} new application(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_capture.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add src/capture.py tests/test_capture.py
git commit -m "feat: add capture pipeline entry point"
```

---

## Task 10: Manual Logger (log.py)

**Files:**
- Create: `src/log.py`
- Test: `tests/test_log.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_log.py
from src.log import prompt_record
from src.record import REVIEW_FLAG


def _answers(values):
    it = iter(values)
    return lambda _prompt: next(it)


def test_prompt_record_builds_manual_record():
    answers = _answers(["Acme", "Engineer", "LinkedIn", "$120k", "J7", "http://x"])
    rec = prompt_record(input_fn=answers, today="2026-06-13")
    assert rec.company == "Acme"
    assert rec.role == "Engineer"
    assert rec.platform == "LinkedIn"
    assert rec.salary == "$120k"
    assert rec.job_id == "J7"
    assert rec.job_url == "http://x"
    assert rec.source == "Manual"
    assert rec.date_applied == "2026-06-13"
    assert rec.review == ""


def test_prompt_record_flags_when_role_missing():
    answers = _answers(["Acme", "", "LinkedIn", "", "", ""])
    rec = prompt_record(input_fn=answers, today="2026-06-13")
    assert rec.review == REVIEW_FLAG
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_log.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.log'`

- [ ] **Step 3: Write minimal implementation**

```python
# src/log.py
from __future__ import annotations

import sys
from datetime import date

from src.record import ApplicationRecord, with_review_flag


def prompt_record(input_fn=input, today: str | None = None) -> ApplicationRecord:
    today = today or date.today().isoformat()
    record = ApplicationRecord(
        date_applied=today,
        company=input_fn("Company: ").strip(),
        role=input_fn("Role: ").strip(),
        platform=input_fn("Platform: ").strip(),
        salary=input_fn("Salary (optional): ").strip(),
        job_id=input_fn("Job ID (optional): ").strip(),
        job_url=input_fn("Job URL (optional): ").strip(),
        source="Manual",
    )
    return with_review_flag(record)


def main() -> int:
    from src.auth import build_services
    from src.config import load_config
    from src.excel_export import write_xlsx
    from src.sheet_writer import GoogleSheet, sync

    config = load_config()
    if not config["sheet_id"]:
        print("ERROR: sheet_id is empty in config.yaml. See README.", file=sys.stderr)
        return 1
    record = prompt_record()
    _, sheets = build_services(config)
    sheet = GoogleSheet(sheets, config["sheet_id"], config["worksheet_name"])
    new = sync(sheet, [record])
    write_xlsx(sheet.get_all_values(), config["xlsx_path"])
    print("Logged." if new else "Already logged (duplicate).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_log.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Run the full suite**

Run: `pytest -v`
Expected: ALL pass (record, platforms, parser, config, excel_export, sheet_writer, gmail_reader, capture, log).

- [ ] **Step 6: Commit**

```bash
git add src/log.py tests/test_log.py
git commit -m "feat: add manual CLI logger"
```

---

## Task 11: README & Scheduling

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write `README.md`**

````markdown
# Job Application Tracker

Automatically logs job applications from Gmail confirmation emails into a Google
Sheet (source of truth) mirrored to a local `applications.xlsx`. Includes a manual
CLI logger and flags low-confidence captures with `⚠ check`.

## One-time setup

### 1. Install
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Google Cloud (Gmail + Sheets API)
1. Go to https://console.cloud.google.com/ → create a project.
2. APIs & Services → Enable APIs → enable **Gmail API** and **Google Sheets API**.
3. APIs & Services → OAuth consent screen → External → add yourself as a Test User.
4. Credentials → Create Credentials → OAuth client ID → **Desktop app**.
5. Download the JSON, rename it to `credentials.json`, place it in this folder.

### 3. Authorize
```powershell
python -m src.auth
```
A browser opens — approve access. This creates `token.json` (cached, no more logins).

### 4. Create the Google Sheet
1. Create a blank Google Sheet, rename the first tab to **Applications**.
2. Copy its ID from the URL: `.../spreadsheets/d/<ID>/edit`.
3. Paste it into `config.yaml` under `sheet_id`.

### 5. Schedule capture every 6 hours
```powershell
schtasks /Create /TN "JobTracker" /SC HOURLY /MO 6 /ST 08:00 ^
  /TR "\"%CD%\.venv\Scripts\python.exe\" -m src.capture"
```
Run this command from the project root so `%CD%` resolves correctly. (All paths in
the code resolve relative to the project, so the task does not depend on a working
directory.)

## Usage
- **Automatic:** runs every 6 hours; nothing to do.
- **Run capture now:** `python -m src.capture`
- **Log manually:** `python -m src.log`
- **Review:** open the Google Sheet or `applications.xlsx`; fix any `⚠ check` rows;
  update the `Status` column as applications progress. Capture only appends, so your
  edits are never overwritten.

## Tests
```powershell
pytest -v
```
````

- [ ] **Step 2: Verify the test suite still passes**

Run: `pytest -v`
Expected: all pass.

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: add setup and usage README"
```

---

## Self-Review Notes (verification against spec)

- **Gmail auto-capture every 6h** → Tasks 7, 9, 11 (scheduler).
- **Google Sheet source of truth** → Task 6 (GoogleSheet + sync).
- **Local xlsx mirror, auto-regenerated** → Task 5 + capture/log call `write_xlsx`.
- **Tiered extraction (subject → sender → body)** → Task 3.
- **Bare emails logged + `⚠ check` flag** → Tasks 1 (`with_review_flag`), 3 (workday/company fixtures).
- **Columns incl. Salary + Job ID** → Task 1 `COLUMNS`, Task 3 extraction.
- **Dedupe (Job ID else Company+Role+Date), idempotent** → Task 6 + Task 9 idempotency test.
- **Manual CLI fallback** → Task 10.
- **Append-only (never clobber edits)** → Task 6 `sync` only appends new rows.
- **Error handling (clear messages, clean exit)** → Task 8 (missing creds), Task 9 (top-level guard + empty sheet_id check).
- **80%+ coverage on parser/platforms/sheet_writer** → Tasks 2, 3, 6 have direct unit tests covering all branches.
- **Read-only Gmail scope** → Task 8 `SCOPES`.
````
