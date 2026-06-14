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
