"""Строки с редактируемыми исходными данными и проверяемыми формулами."""

from decimal import Decimal
from io import BytesIO

from xlsxwriter import Workbook

from .word import MARK

KINDS = {"daily": "За день", "annual": "Годовая", "percent": "Разовый %", "fixed": "Сумма"}
COLUMNS = [
    "Основание",
    "Начисление",
    "База / сумма",
    "Ставка, %",
    "Начало",
    "Конец",
    "Дней",
    "Дней в году",
    "Начислено",
]


class PenaltySheet:
    def __init__(self, book):
        self.sheet = book.add_worksheet("Расчёт")
        self.sheet.hide_gridlines(2)
        self.sheet.set_landscape()
        self.sheet.set_paper(9)
        self.sheet.fit_to_pages(1, 0)
        self.sheet.repeat_rows(0, 4)
        self.sheet.set_footer("&LЧерновик&RСтраница &P / &N")
        self.sheet.freeze_panes(5, 2)

        def style(**options):
            return book.add_format(dict(font_name="Calibri", valign="vcenter", **options))

        self.heading = style(bg_color="#153E4A", bold=True, font_color="white", text_wrap=True)
        self.note = style(bg_color="#EDF3F2", font_color="#254858", text_wrap=True)
        self.label = style(font_color="#233D46", text_wrap=True, bottom=1, bottom_color="#DAE5E4")
        self.money = style(bg_color="#E0F1EC", num_format="#,##0.00", bold=True)
        self.inputs = {
            k: style(font_color="#164F91", bg_color="#EFF5FD", num_format=v)
            for k, v in dict(
                amount="#,##0.00", date="dd.mm.yyyy", rate="0.00####", year="0"
            ).items()
        }

    def setup(self, calc):
        s = self.sheet
        for i, width in enumerate([37, 16, 20, 14, 15, 15, 10, 12, 21]):
            s.set_column(i, i, width)
        s.set_row(0, 36)
        s.merge_range(
            "A1:I1", f"{MARK}     ·     {calc.title}     /     {calc.currency}", self.heading
        )
        s.set_row(1, 32)
        s.merge_range(
            "A2:I2",
            "Синие ячейки — исходные данные. Ставка 0,1 означает 0,1 %. Обе даты включены. Округление по каждой строке до 0,01.",
            self.note,
        )
        s.set_row(2, 28)
        s.merge_range(
            "A3:I3",
            "При изменении долга или ставки используйте отдельные периоды. Проверьте основания, даты, отсутствие двойного начисления и ограничения суммы.",
            self.note,
        )
        s.set_row(4, 32)
        s.write_row(4, 0, COLUMNS, self.heading)

    def charge(self, n, item):
        s = self.sheet
        row = n - 1
        s.set_row(row, max(34, 16 * (1 + len(item.basis) // 30)))
        s.write_string(row, 0, item.basis, self.label)
        s.write_string(row, 1, KINDS[item.kind], self.label)
        s.write_number(row, 2, item.amount, self.inputs["amount"])
        checks = [f"ISNUMBER(C{n})", f"C{n}>0"]
        expression = f"C{n}"
        if item.kind != "fixed":
            s.write_number(row, 3, item.rate, self.inputs["rate"])
            checks.extend([f"ISNUMBER(D{n})", f"D{n}>0"])
            expression += f"*D{n}/100"
        if item.start:
            s.write_datetime(row, 4, item.start, self.inputs["date"])
            s.write_datetime(row, 5, item.end, self.inputs["date"])
            days = f"=IF(AND(ISNUMBER(E{n}),ISNUMBER(F{n}),F{n}>=E{n}),F{n}-E{n}+1,NA())"
            s.write_formula(row, 6, days, self.label, item.days)
            expression += f"*G{n}"
        if item.year_days:
            s.write_number(row, 7, item.year_days, self.inputs["year"])
            checks.append(f"OR(H{n}=360,H{n}=365,H{n}=366)")
            expression += f"/H{n}"
        formula = f"=IF(AND({','.join(checks)}),ROUND({expression},2),NA())"
        s.write_formula(row, 8, formula, self.money, float(item.total))

    def render(self, calc):
        self.setup(calc)
        for i, charge in enumerate(calc.rows, 6):
            self.charge(i, charge)
        last = 5 + len(calc.rows)
        total = sum(row.total for row in calc.rows)
        if total > Decimal("9999999999999"):
            raise ValueError("Слишком большой итог для точности Excel")
        self.sheet.set_row(last, 28)
        self.sheet.merge_range(last, 0, last, 7, "Итого · " + calc.currency, self.heading)
        self.sheet.write_formula(last, 8, f"=ROUND(SUM(I6:I{last}),2)", self.money, float(total))
        return f"{total:.2f} {calc.currency}"


def excel(calc):
    buf = BytesIO()
    with Workbook(
        buf, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        total = PenaltySheet(book).render(calc)
    return buf.getvalue(), total
