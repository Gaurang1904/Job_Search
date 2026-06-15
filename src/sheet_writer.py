from __future__ import annotations

from src.record import COLUMNS, ApplicationRecord

_JOB_ID_IDX = COLUMNS.index("Job ID")
_COMPANY_IDX = COLUMNS.index("Company")
_ROLE_IDX = COLUMNS.index("Role")
_DATE_IDX = COLUMNS.index("Date Applied")
_STATUS_IDX = COLUMNS.index("Status")
_JOB_URL_IDX = COLUMNS.index("Job URL")


_LINK_ICON = "🔗"


def _as_link(url: str) -> str:
    """Render a URL as a short clickable link icon instead of a long raw URL."""
    url = (url or "").strip()
    if not url:
        return ""
    return f'=HYPERLINK("{url.replace(chr(34), "%22")}","{_LINK_ICON}")'


def _row_for_sheet(record) -> list[str]:
    row = record.to_row()
    row[_JOB_URL_IDX] = _as_link(row[_JOB_URL_IDX])
    return row

# Statuses still "open" — an outcome email may transition these. Already-resolved
# rows (Rejected/Offer) and user-set ones are left alone.
_OPEN_STATUSES = {"applied", "incomplete", "message", "applied (bulk)", ""}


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
        sheet.append_rows([_row_for_sheet(r) for r in new])
    return new


def _cell(row, idx) -> str:
    return (row[idx] if idx < len(row) else "").strip()


def _companies_match(a: str, b: str) -> bool:
    a, b = a.strip().lower(), b.strip().lower()
    if not a or not b:
        return False
    return a == b or a in b or b in a


def find_match_row(values, outcome) -> int | None:
    """Return the 1-based sheet row number of the open application an outcome
    belongs to, or None. Matches on company (and role when both have one); on
    ties, prefers the most recent (last) matching row.
    """
    if not outcome.company:
        return None
    match = None
    for i, row in enumerate(values[1:], start=2):  # skip header; sheet rows are 1-based
        if _cell(row, _STATUS_IDX).lower() not in _OPEN_STATUSES:
            continue
        if not _companies_match(outcome.company, _cell(row, _COMPANY_IDX)):
            continue
        row_role = _cell(row, _ROLE_IDX).lower()
        if outcome.role and row_role and outcome.role.lower() not in row_role and row_role not in outcome.role.lower():
            continue
        match = i  # keep scanning to prefer the latest matching row
    return match


def apply_outcomes(sheet, outcomes) -> int:
    """Update the Status of existing rows from outcome emails. Returns the count
    updated. Unmatched outcomes are ignored (never create or corrupt rows)."""
    updated = 0
    values = sheet.get_all_values()
    for outcome in outcomes:
        row_number = find_match_row(values, outcome)
        if row_number is None:
            continue
        sheet.update_status(row_number, outcome.status)
        row = values[row_number - 1]
        while len(row) <= _STATUS_IDX:  # keep local view in sync for the rest of the batch
            row.append("")
        row[_STATUS_IDX] = outcome.status
        updated += 1
    return updated


class GoogleSheet:
    """Thin repository over the Google Sheets API (no parsing logic here)."""

    def __init__(self, service, sheet_id: str, worksheet: str = "Applications"):
        self._service = service
        self._sheet_id = sheet_id
        self._worksheet = worksheet

    def get_all_values(self, value_render: str = "FORMATTED_VALUE"):
        resp = (
            self._service.spreadsheets()
            .values()
            .get(
                spreadsheetId=self._sheet_id,
                range=self._worksheet,
                valueRenderOption=value_render,
            )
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

    def update_status(self, row_number: int, status: str):
        column = chr(ord("A") + _STATUS_IDX)  # Status is column H
        self._service.spreadsheets().values().update(
            spreadsheetId=self._sheet_id,
            range=f"{self._worksheet}!{column}{row_number}",
            valueInputOption="USER_ENTERED",
            body={"values": [[status]]},
        ).execute()
