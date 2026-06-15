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

    new, updated = run(messages, sheet, str(xlsx))

    assert len(new) == 2
    assert updated == 0
    values = sheet.get_all_values()
    assert values[0] == COLUMNS
    assert {row[1] for row in values[1:]} == {"Globex", "Initech"}
    wb = load_workbook(xlsx)
    assert wb.active.max_row == 3  # header + 2


def test_run_is_idempotent(eml, fake_sheet, tmp_path):
    sheet = fake_sheet()
    xlsx = tmp_path / "applications.xlsx"
    messages = _messages(eml, ["indeed_rich.eml"])

    first, _ = run(messages, sheet, str(xlsx))
    second, _ = run(messages, sheet, str(xlsx))

    assert len(first) == 1
    assert second == []  # no duplicate added on second run
    assert len(sheet.get_all_values()) == 2  # header + 1


def test_run_applies_outcome_to_matching_row(eml, fake_sheet, tmp_path):
    sheet = fake_sheet()
    xlsx = tmp_path / "applications.xlsx"
    status_idx = COLUMNS.index("Status")

    # First batch: an Optimspace application is recorded as Applied.
    run([eml("real_recooty.eml")], sheet, str(xlsx))
    applied_row = sheet.get_all_values()[1]
    assert applied_row[COLUMNS.index("Company")] == "Optimspace"
    assert applied_row[status_idx] == "Applied"

    # Second batch: an Optimspace rejection flips that same row to Rejected.
    new, updated = run([eml("outcome_rejection.eml")], sheet, str(xlsx))

    assert new == []           # outcome is not a new application
    assert updated == 1
    rows = sheet.get_all_values()
    assert len(rows) == 2      # no new row added
    assert rows[1][status_idx] == "Rejected"


def test_run_ignores_outcome_with_no_matching_row(eml, fake_sheet, tmp_path):
    sheet = fake_sheet()
    xlsx = tmp_path / "applications.xlsx"
    # Rejection arrives with no matching application in the sheet.
    new, updated = run([eml("outcome_rejection.eml")], sheet, str(xlsx))
    assert updated == 0
    # Only the header exists (or nothing appended) — never a bogus row.
    assert all(r != [] for r in sheet.get_all_values())
    assert len(sheet.get_all_values()) <= 1
