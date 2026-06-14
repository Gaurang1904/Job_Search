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
