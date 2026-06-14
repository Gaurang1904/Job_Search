from __future__ import annotations

from openpyxl import Workbook


def write_xlsx(values, path: str, sheet_title: str = "Applications") -> None:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = sheet_title
    for row in values:
        worksheet.append(list(row))
    workbook.save(path)
