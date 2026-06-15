from openpyxl import load_workbook

from src.excel_export import write_xlsx


def test_write_xlsx_roundtrip(tmp_path):
    values = [
        ["Date Applied", "Company", "Role"],
        ["2026-06-13", "Acme", "Engineer"],
        ["2026-06-12", "Globex", "Analyst"],
    ]
    out = tmp_path / "applications.xlsx"
    write_xlsx(values, str(out))

    wb = load_workbook(out)
    ws = wb.active
    assert ws.title == "Applications"
    assert [c.value for c in ws[1]] == ["Date Applied", "Company", "Role"]
    assert [c.value for c in ws[2]] == ["2026-06-13", "Acme", "Engineer"]
    assert ws.max_row == 3


def test_write_xlsx_empty(tmp_path):
    out = tmp_path / "empty.xlsx"
    write_xlsx([], str(out))
    wb = load_workbook(out)
    assert wb.active.max_row == 1  # openpyxl keeps one empty row


def test_write_xlsx_renders_hyperlink_formula_as_real_link(tmp_path):
    values = [
        ["Company", "Job URL"],
        ["Acme", '=HYPERLINK("https://jobs.example.com/123","Open")'],
        ["Globex", ""],
    ]
    out = tmp_path / "links.xlsx"
    write_xlsx(values, str(out))

    wb = load_workbook(out)
    ws = wb.active
    link_cell = ws.cell(row=2, column=2)
    assert link_cell.value == "Open"
    assert link_cell.hyperlink.target == "https://jobs.example.com/123"
    assert ws.cell(row=3, column=2).value in (None, "")
