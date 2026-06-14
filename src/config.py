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
