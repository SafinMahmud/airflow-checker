"""Writes the list of import issues back to Excel, for whoever owns the original file."""
import io

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font

from .excel_import import Issue


def issues_workbook(issues: list[Issue]) -> bytes:
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Issues")
    sheet.freeze_panes = "A2"
    for column, width in zip("ABCD", (10, 16, 24, 80)):
        sheet.column_dimensions[column].width = width

    def cell(value, bold=False):
        item = WriteOnlyCell(sheet, value=value)
        if isinstance(value, str):
            item.data_type = "s"       # text from an upload must never run as a formula
        item.font = Font(bold=bold)
        return item

    sheet.append([cell(h, bold=True) for h in ("Excel row", "Room", "Issue", "Details")])
    for issue in issues:
        sheet.append([cell(issue.row or "Whole file"), cell(issue.room), cell(issue.code.replace("_", " ")),
                      cell(issue.message)])
    stream = io.BytesIO()
    book.save(stream)
    return stream.getvalue()
