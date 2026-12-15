from io import BytesIO

import xlrd
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter


def check_size(rows, cols):
    if rows * cols > 2000000:
        raise ValueError("Лист слишком велик. Выделите нужный диапазон в отдельный файл.")


def xlsx(raw):
    book = load_workbook(BytesIO(raw), read_only=True, keep_links=False)
    cache = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    try:
        for sheet in book:
            check_size(sheet.max_row or 0, sheet.max_column or 0)
            for n, (row, values) in enumerate(zip(sheet.rows, cache[sheet.title].values), 1):
                cells = []
                for cell, value in zip(row, values):
                    if cell.value is None:
                        continue
                    text = str(cell.value)
                    if cell.data_type == "f":
                        text += (
                            f" (сохранено {value})"
                            if value is not None
                            else " (нет сохранённого значения)"
                        )
                    cells.append(f"{cell.coordinate} {text}")
                yield f"{sheet.title} · строка {n}", " | ".join(cells)
    finally:
        book.close()
        cache.close()


def xls(raw):
    book = xlrd.open_workbook(file_contents=raw)
    for sheet in book.sheets():
        check_size(sheet.nrows, sheet.ncols)
        for n in range(sheet.nrows):
            cells = [
                f"{get_column_letter(i)}{n + 1} {v}"
                for i, v in enumerate(sheet.row_values(n), 1)
                if v != ""
            ]
            yield f"{sheet.name} · строка {n + 1}", " | ".join(cells)
