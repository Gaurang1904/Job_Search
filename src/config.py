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
    # Targeted at application confirmations / ATS senders. The classifier does the
    # final filtering; this keeps the candidate set small and relevant so we don't
    # pull in job alerts, invitations, and marketing from broad `from:` rules.
    senders = (
        "from:indeedapply@indeed.com OR from:match.indeed.com OR "
        "from:recooty.com OR from:kekamail.com OR from:myworkday.com OR "
        "from:greenhouse.io OR from:lever.co OR from:ashbyhq.com OR "
        "from:smartrecruiters.com OR from:zohorecruit.com OR from:freshteam.com"
    )
    subjects = (
        'subject:"thank you for applying" OR subject:"thank you for your application" OR '
        'subject:"application received" OR subject:"application has been" OR '
        'subject:"your recent job application" OR subject:"complete your application" OR '
        'subject:"your application was sent" OR subject:"you applied"'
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
