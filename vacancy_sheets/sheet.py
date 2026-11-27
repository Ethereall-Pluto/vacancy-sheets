"""Everything Google Sheets: header, formulas, dropdown, highlighting, rows."""

from datetime import date

from babel import Locale, UnknownLocaleError
from babel.numbers import get_decimal_symbol

from .feed import Vacancy

HEADER = ["Found", "Posted", "Title", "Category", "Link", "Status", "Applied on", "Notes"]
FORMULA_COLUMNS = ["Days since posted", "Next step"]
STATUSES = ["New", "Applied", "Interview", "Offer", "Rejected", "Skipped"]
LINK_COLUMN = HEADER.index("Link")
FOLLOW_UP_DAYS = 7

RED = {"red": 0.96, "green": 0.80, "blue": 0.80}
GREEN = {"red": 0.80, "green": 0.92, "blue": 0.82}
GREY = {"red": 0.90, "green": 0.90, "blue": 0.90}


def argument_separator(locale: str) -> str:
    """Google Sheets parses formulas in the spreadsheet's locale.

    Where the decimal mark is a comma (uk_UA, de_DE, ...), function arguments
    are separated by ';' instead of ','.
    """
    try:
        decimal = get_decimal_symbol(Locale.parse(locale))
    except (UnknownLocaleError, ValueError):
        decimal = "."
    return ";" if decimal == "," else ","


def header_formulas(sep: str) -> list[str]:
    """One ARRAYFORMULA per computed column, placed in the header row.

    Columns: B Posted, F Status, G Applied on.
    """
    days = f'={{"Days since posted";ARRAYFORMULA(IF(B2:B=""{sep}""{sep}TODAY()-B2:B))}}'
    follow_up = f'(F2:F="Applied")*(G2:G<>"")*(TODAY()-G2:G>={FOLLOW_UP_DAYS})'
    next_step = (
        f'={{"Next step";ARRAYFORMULA(IF(C2:C=""{sep}""{sep}'
        f'IF({follow_up}{sep}"Follow up"{sep}IF(F2:F="New"{sep}"Decide"{sep}""))))}}'
    )
    return [days, next_step]


def highlight_rules(sheet_id: int, sep: str) -> list[dict]:
    """Conditional formatting: red follow-up, green offer, grey closed."""
    columns = len(HEADER) + len(FORMULA_COLUMNS)
    rules = [
        ('=$J2="Follow up"', RED),
        ('=$F2="Offer"', GREEN),
        (f'=OR($F2="Rejected"{sep}$F2="Skipped")', GREY),
    ]
    return [
        {
            "addConditionalFormatRule": {
                "index": index,
                "rule": {
                    "ranges": [{"sheetId": sheet_id, "startRowIndex": 1,
                                "startColumnIndex": 0, "endColumnIndex": columns}],
                    "booleanRule": {
                        "condition": {"type": "CUSTOM_FORMULA",
                                      "values": [{"userEnteredValue": formula}]},
                        "format": {"backgroundColor": color},
                    },
                },
            }
        }
        for index, (formula, color) in enumerate(rules)
    ]


def status_dropdown(sheet_id: int) -> dict:
    column = HEADER.index("Status")
    return {
        "setDataValidation": {
            "range": {"sheetId": sheet_id, "startRowIndex": 1,
                      "startColumnIndex": column, "endColumnIndex": column + 1},
            "rule": {
                "condition": {"type": "ONE_OF_LIST",
                              "values": [{"userEnteredValue": s} for s in STATUSES]},
                "showCustomUi": True,
                "strict": True,
            },
        }
    }


def to_row(vacancy: Vacancy, found: date) -> list[str]:
    posted = vacancy.posted.isoformat() if vacancy.posted else ""
    return [found.isoformat(), posted, vacancy.title, vacancy.category, vacancy.link, "New", "", ""]


class VacancySheet:
    """Wraps a gspread Worksheet. Tests pass a fake with the same methods."""

    def __init__(self, worksheet):
        self.worksheet = worksheet

    def ensure_layout(self) -> bool:
        """Create header, formulas, dropdown and highlighting once. True if created."""
        first_row = self.worksheet.row_values(1)
        if first_row[: len(HEADER)] == HEADER:
            return False
        if any(cell.strip() for cell in first_row):
            raise ValueError(
                f"Worksheet {self.worksheet.title!r} already has a different header: {first_row}"
            )
        sep = argument_separator(self.worksheet.spreadsheet.locale)
        self.worksheet.update(
            values=[HEADER + header_formulas(sep)], range_name="A1", value_input_option="USER_ENTERED"
        )
        sheet_id = self.worksheet.id
        self.worksheet.spreadsheet.batch_update(
            {"requests": [status_dropdown(sheet_id), *highlight_rules(sheet_id, sep)]}
        )
        return True

    def known_links(self) -> set[str]:
        links = self.worksheet.col_values(LINK_COLUMN + 1)[1:]
        return {link for link in links if link}

    def append(self, vacancies: list[Vacancy], found: date) -> int:
        if not vacancies:
            return 0
        rows = [to_row(v, found) for v in vacancies]
        self.worksheet.append_rows(rows, value_input_option="USER_ENTERED", table_range="A1")
        return len(rows)
