"""XLSX and CSV reader."""

import csv
import io
import zipfile

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

from gymlog.application.exception import RequestInvalidError
from gymlog.application.interfaces.sheet_reader import ISheetReader
from gymlog.domain.importing import Cell
from gymlog.domain.importing import Sheet

MAX_BYTES = 5 * 1024 * 1024
MAX_UNPACKED_BYTES = 60 * 1024 * 1024
MAX_ROWS = 2000
MAX_COLUMNS = 200


class SheetReader(ISheetReader):
    """Reads small personal spreadsheets."""

    def read(self, filename: str, content: bytes) -> list[Sheet]:
        """Return the grids of every sheet."""
        if len(content) > MAX_BYTES:
            raise RequestInvalidError(message="Файл більший за 5 МБ")
        name = filename.casefold()
        if name.endswith(".csv"):
            return [Sheet(filename, _csv_grid(content))]
        if name.endswith(".xlsx"):
            return _xlsx_sheets(content)
        raise RequestInvalidError(message="Підтримуються лише файли XLSX та CSV")


def _csv_grid(content: bytes) -> list[list[Cell]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise RequestInvalidError(message="Збережіть CSV у кодуванні UTF-8") from exc
    try:
        dialect: type[csv.Dialect] | str = csv.Sniffer().sniff(
            text[:4096], delimiters=",;\t"
        )
    except csv.Error:
        dialect = "excel"
    rows = csv.reader(io.StringIO(text), dialect)
    return [list(row[:MAX_COLUMNS]) for _, row in zip(range(MAX_ROWS), rows)]  # noqa: B905


def _xlsx_sheets(content: bytes) -> list[Sheet]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(i.file_size for i in archive.infolist()) > MAX_UNPACKED_BYTES:
                raise RequestInvalidError(message="Файл завеликий")
        book = openpyxl.load_workbook(
            io.BytesIO(content), read_only=True, data_only=True
        )
        return [
            Sheet(
                sheet.title,
                [
                    list(row)
                    for row in sheet.iter_rows(
                        max_row=MAX_ROWS, max_col=MAX_COLUMNS, values_only=True
                    )
                ],
            )
            for sheet in book.worksheets
        ]
    except (InvalidFileException, zipfile.BadZipFile, KeyError, ValueError) as exc:
        raise RequestInvalidError(message="Не вдалося прочитати XLSX") from exc
