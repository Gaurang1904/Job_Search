# Job Application Tracker — Design Spec

**Date:** 2026-06-13
**Status:** Approved (pending spec review)

## 1. Purpose

Automatically capture every job application I submit — across LinkedIn, Indeed,
Naukri, Wellfound, and company career pages — into a spreadsheet, with no manual
effort for the common case. The spreadsheet must be accessible anywhere (Google
Sheet, source of truth) and also exist as a local Excel file (`applications.xlsx`).

Nothing should ever be silently lost, and no data should be fabricated when an
email is too sparse to parse — sparse cases are flagged for human review instead.

## 2. Requirements

### Functional
- Read job-application confirmation emails from Gmail automatically on a schedule.
- Extract per application: Date Applied, Company, Role, Platform, Salary, Job ID,
  Job URL, Status, Source, Review flag, Notes.
- Write new applications to a Google Sheet (source of truth).
- Mirror the full sheet to a local `applications.xlsx` after every run.
- Provide a manual CLI logger for applications email did not capture (referrals,
  portals that send no email, on-the-spot logging).
- Deduplicate: running the capture repeatedly must never create duplicate rows.
- Flag low-confidence captures (missing Company or Role) with `⚠ check` rather
  than dropping or guessing them.

### Non-functional
- **Idempotent:** running capture N times yields the same rows.
- **Append-only for capture:** never overwrites the user's manual edits (Status,
  Notes, corrected fields).
- **Resilient:** API/auth failures log a clear message and exit cleanly; the next
  scheduled run retries. No partial writes.
- **Testable in isolation:** parsing never touches Google APIs; writers never parse.
- **Private:** credentials and tokens are gitignored; read-only Gmail scope.

## 3. Capture Strategy

Confirmation emails fall into two buckets:

- **Rich emails** (LinkedIn, Indeed, Naukri, Wellfound, many Greenhouse/Lever):
  subject or body contains "applying to {Role} at {Company}" — parsed cleanly.
- **Bare emails** ("Thank you for applying!"): body is useless, but the email
  still yields Date (timestamp), often Company (sender domain), and sometimes Role
  (subject line).

### Tiered, best-effort extraction (per email)
1. Subject-line patterns → Role, Company.
2. Sender domain → Platform, Company fallback.
3. Body patterns → Job URL, Job ID, Salary.
4. Fill whatever was found; leave the rest blank.
5. Confidence score: if Company **or** Role is missing → set `Review? = ⚠ check`.

### Sparse-email policy
Emails too bare to identify the company are **still logged**, flagged `⚠ check`,
so the user sees "something was applied to on this date" and can fix it. Nothing
is skipped; nothing is invented.

## 4. Architecture & Data Flow

```
            ┌─────────────────────────────────────┐
            │ Windows Task Scheduler (every 6 hours)│
            └──────────────────┬────────────────────┘
                               │ runs
                               ▼
   ┌──────────────┐   ┌──────────────────────┐
   │   Gmail API  │──▶│   capture.py          │
   │ (read-only)  │   │  - fetch new confirms │
   └──────────────┘   │  - parse each email   │
                      │  - dedupe vs sheet    │
   ┌──────────────┐   │  - append new rows    │
   │  log.py CLI  │──▶│                       │
   │ (manual add) │   └─────────┬─────────────┘
   └──────────────┘             │ writes
                    ┌───────────┴───────────┐
                    ▼                       ▼
           ┌─────────────────┐    ┌──────────────────┐
           │ Google Sheet    │───▶│ applications.xlsx │
           │ (source of      │    │ (local mirror,    │
           │  truth)         │    │  auto-regenerated)│
           └─────────────────┘    └──────────────────┘
```

### Automatic flow (every 6 hours, unattended)
1. Task Scheduler triggers `capture.py`.
2. `auth.py` loads the cached token → Gmail + Sheets clients.
3. `gmail_reader.py` runs a scoped Gmail search (recent window — default last 2
   days, a safe overlap for a 6-hour cadence — plus sender/subject filters) →
   candidate emails.
4. For each email, `parser.py` + `platforms.py` run tiered extraction → an
   `ApplicationRecord`, flagging low-confidence rows.
5. `sheet_writer.py` reads existing rows, dedupes, appends only new rows to the
   Google Sheet.
6. `excel_export.py` dumps the entire sheet to `applications.xlsx`.

### Manual flow
`python src/log.py` prompts for fields (Date defaults to today, Status to
`Applied`, Source = `Manual`), writes to the Sheet, regenerates the xlsx.

### Review loop
User opens the Sheet or xlsx anytime, fixes `⚠ check` rows, updates `Status` as
applications progress. Capture only appends, so edits are never clobbered.

## 5. Components & File Layout

```
JOBSYSTEM/
├── config.yaml              # schedule, Gmail query, sheet ID, paths
├── credentials.json         # Google OAuth client (downloaded once, gitignored)
├── token.json               # cached auth token (auto-created, gitignored)
├── .gitignore
├── requirements.txt
├── README.md                # setup + usage
│
├── src/
│   ├── auth.py              # Google OAuth → Gmail + Sheets clients
│   ├── gmail_reader.py      # fetch emails matching the search query
│   ├── parser.py            # tiered extraction → ApplicationRecord (+confidence)
│   ├── platforms.py         # sender-domain → platform/company lookup
│   ├── sheet_writer.py      # dedupe + append rows to Google Sheet
│   ├── excel_export.py      # dump sheet → applications.xlsx (openpyxl)
│   ├── record.py            # ApplicationRecord dataclass + column schema
│   ├── capture.py           # ENTRY POINT: scheduled auto-capture pipeline
│   └── log.py               # ENTRY POINT: manual CLI logger
│
├── tests/
│   ├── fixtures/            # sample .eml files (LinkedIn, Indeed, bare, etc.)
│   ├── test_parser.py
│   ├── test_platforms.py
│   ├── test_sheet_writer.py # dedupe logic
│   └── test_excel_export.py
│
└── applications.xlsx        # generated output (gitignored)
```

Each module has a single responsibility: `parser.py` never calls Google;
`sheet_writer.py` never parses email.

## 6. Data Schema

`ApplicationRecord` — one row, columns in order:

```
Date Applied | Company | Role | Platform | Salary | Job ID | Job URL | Status | Source | Review? | Notes
```

- **Status** defaults to `Applied` (later: Interview / Rejected / Offer).
- **Source** is `Email` or `Manual`.
- **Review?** is blank or `⚠ check`.
- **Salary** / **Job ID** auto-filled when present in the email, else blank.

## 7. Error Handling

- **Auth failure / expired token:** clear message to re-run `auth.py`; no silent crash.
- **API down / rate-limited:** retry with backoff, then log and exit cleanly; next
  run retries. No partial writes.
- **Concurrent edits:** Sheets API handles concurrency — no file locks (a key
  reason for choosing Sheets over a raw shared file).
- **xlsx drift:** mirror is regenerated fresh each run, so it cannot drift.
- **Dedupe key:** `Job ID` when present; otherwise `Company + Role + Date Applied`.

## 8. Testing

- **Parser:** tested against real saved `.eml` fixtures — LinkedIn, Indeed,
  Naukri, Wellfound, and a bare Workday-style email.
- **Platforms:** sender-domain → platform/company mapping.
- **Sheet writer:** dedupe logic with mock existing rows.
- **Excel export:** schema/ordering correctness with mock data.
- **Coverage target:** 80%+ on `parser.py`, `platforms.py`, `sheet_writer.py`.

## 9. Setup (one-time, ~15 min)

1. Create a Google Cloud project; enable Gmail API + Sheets API.
2. Download `credentials.json` into the project folder.
3. Run `python src/auth.py` once → approve in browser → `token.json` cached.
4. Create an empty Google Sheet; paste its ID into `config.yaml`.
5. Register `capture.py` in Windows Task Scheduler (every 6 hours).

## 10. Out of Scope (YAGNI)

- Browser extension / page scraping (chose Gmail-based capture instead).
- Multi-user support.
- Web dashboard / UI (the Sheet is the UI).
- Automatic status detection from later emails (interview/rejection) — manual for now.
- Analytics / charts.

## 11. Tech Stack

- Python 3.11+
- `google-api-python-client`, `google-auth-oauthlib` (Gmail + Sheets)
- `openpyxl` (xlsx export)
- `PyYAML` (config)
- `pytest` (tests)
