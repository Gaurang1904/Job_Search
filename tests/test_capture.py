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
