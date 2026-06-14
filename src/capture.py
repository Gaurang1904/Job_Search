from __future__ import annotations

import sys

from src.parser import parse_email
from src.excel_export import write_xlsx
from src.sheet_writer import sync


def run(messages, sheet, xlsx_path: str):
    records = [r for r in (parse_email(msg) for msg in messages) if r is not None]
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
