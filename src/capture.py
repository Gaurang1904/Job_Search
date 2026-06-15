from __future__ import annotations

import sys

from src.parser import parse_email, parse_outcome
from src.excel_export import write_xlsx
from src.sheet_writer import apply_outcomes, sync


def run(messages, sheet, xlsx_path: str):
    """Process a batch of emails. Returns (new_records, updated_count).

    Application confirmations are appended (deduped); follow-up outcome emails
    (rejection/interview/offer) update the Status of the matching existing row.
    """
    applications = []
    outcomes = []
    for msg in messages:
        record = parse_email(msg)
        if record is not None:
            applications.append(record)
            continue
        outcome = parse_outcome(msg)
        if outcome is not None:
            outcomes.append(outcome)

    new = sync(sheet, applications)
    updated = apply_outcomes(sheet, outcomes)
    write_xlsx(sheet.get_all_values(), xlsx_path)
    return new, updated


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
        new, updated = run(messages, sheet, config["xlsx_path"])
    except Exception as exc:  # noqa: BLE001 - top-level guard for scheduled run
        print(f"ERROR during capture: {exc}", file=sys.stderr)
        return 1
    print(f"Capture complete. Added {len(new)} new, updated {updated} status(es).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
