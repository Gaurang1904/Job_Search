from __future__ import annotations

import re

from openpyxl import Workbook
from openpyxl.styles import Font

# Matches a Google Sheets =HYPERLINK("url","label") cell so we can turn it into a
# real, clickable Excel hyperlink instead of dumping the formula text.
_HYPERLINK_RE = re.compile(r'^=HYPERLINK\("(.*?)","(.*?)"\)$', re.I)
_LINK_FONT = Font(color="1155CC", underline="single")


def write_xlsx(values, path: str, sheet_title: str = "Applications") -> None:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = sheet_title
    for r, row in enumerate(values, start=1):
        for c, value in enumerate(row, start=1):
            cell = worksheet.cell(row=r, column=c)
            match = _HYPERLINK_RE.match(value) if isinstance(value, str) else None
            if match:
                url, label = match.group(1), match.group(2)
                cell.value = label
                cell.hyperlink = url
                cell.font = _LINK_FONT
            else:
                cell.value = value
    workbook.save(path)
