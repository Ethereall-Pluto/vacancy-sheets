from datetime import date
from pathlib import Path

import pytest

from vacancy_sheets import config, feed, filters
from vacancy_sheets.sheet import (
    HEADER, STATUSES, VacancySheet, argument_separator, header_formulas, highlight_rules,
)

RSS = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Djinni</title>
<item>
  <title>Junior CAD Drafter</title>
  <link>https://djinni.co/jobs/1-junior-cad/</link>
  <description>&lt;p&gt;Work in &lt;b&gt;AutoCAD&lt;/b&gt; &amp;amp; Python&lt;/p&gt;</description>
  <category>Engineering / CAD Design</category>
  <pubDate>Mon, 26 Oct 2026 09:15:00 +0200</pubDate>
</item>
<item>
  <title>Sales Manager</title>
  <link>https://djinni.co/jobs/2-sales/</link>
  <description>Cold calling, Python is a plus</description>
  <category>Sales</category>
  <pubDate>Tue, 27 Oct 2026 10:00:00 +0200</pubDate>
</item>
</channel></rss>"""


def vacancy(link="https://x/1", title="Python dev", description=""):
    return feed.Vacancy(title=title, link=link, description=description, category="IT", posted=date(2026, 10, 1))


# --- feed -------------------------------------------------------------------

def test_parse_turns_items_into_vacancies():
    items = feed.parse(RSS)
    assert [v.title for v in items] == ["Junior CAD Drafter", "Sales Manager"]
    first = items[0]
    assert first.description == "Work in AutoCAD & Python"
    assert first.category == "Engineering / CAD Design"
    assert first.posted == date(2026, 10, 26)


def test_item_without_link_fails_fast():
    broken = "<rss><channel><item><title>No link</title></item></channel></rss>"
    with pytest.raises(ValueError, match="without a link"):
        feed.parse(broken)


# --- filters ----------------------------------------------------------------

def test_stop_words_beat_include_words():
    items = feed.parse(RSS)
    selected = filters.select(items, include=["Python"], exclude=["cold calling"], known_links=set())
    assert [v.title for v in selected] == ["Junior CAD Drafter"]


def test_include_is_case_insensitive_and_checks_description():
    v = vacancy(title="Engineer", description="We use autocad daily")
    assert filters.select([v], include=["AutoCAD"], exclude=[], known_links=set()) == [v]


def test_links_already_in_sheet_or_repeated_across_feeds_are_skipped():
    a, b, a_again = vacancy("https://x/a"), vacancy("https://x/b"), vacancy("https://x/a")
    selected = filters.select([a, b, a_again], include=[], exclude=[], known_links={"https://x/b"})
    assert selected == [a]


# --- locale-aware formulas ----------------------------------------------------

@pytest.mark.parametrize("locale, sep", [("en_US", ","), ("en_GB", ","), ("uk_UA", ";"), ("de_DE", ";"), ("", ",")])
def test_argument_separator_follows_decimal_mark(locale, sep):
    assert argument_separator(locale) == sep


def test_formulas_use_the_separator_everywhere():
    for formula in header_formulas(";"):
        inside_functions = formula.split("ARRAYFORMULA", 1)[1]
        assert "," not in inside_functions
    days, next_step = header_formulas(",")
    assert days.startswith('={"Days since posted";ARRAYFORMULA(')
    assert '"Follow up"' in next_step and ">=7" in next_step


def test_highlight_rules_cover_follow_up_offer_and_closed():
    rules = highlight_rules(sheet_id=5, sep=";")
    formulas = [r["addConditionalFormatRule"]["rule"]["booleanRule"]["condition"]["values"][0]["userEnteredValue"]
                for r in rules]
    assert formulas == ['=$J2="Follow up"', '=$F2="Offer"', '=OR($F2="Rejected";$F2="Skipped")']


# --- sheet ------------------------------------------------------------------

class FakeSpreadsheet:
    def __init__(self, locale):
        self.locale = locale
        self.requests = []

    def batch_update(self, body):
        self.requests.extend(body["requests"])


class FakeWorksheet:
    """Same methods as gspread.Worksheet, backed by a list of rows."""

    def __init__(self, rows=None, locale="uk_UA"):
        self.rows = [list(r) for r in (rows or [])]
        self.spreadsheet = FakeSpreadsheet(locale)
        self.title = "Vacancies"
        self.id = 7

    def row_values(self, n):
        return self.rows[n - 1] if len(self.rows) >= n else []

    def col_values(self, n):
        return [row[n - 1] if len(row) >= n else "" for row in self.rows]

    def update(self, values, range_name, value_input_option):
        assert range_name == "A1" and value_input_option == "USER_ENTERED"
        if self.rows:
            self.rows[0] = values[0]
        else:
            self.rows.append(values[0])

    def append_rows(self, values, value_input_option, table_range):
        assert value_input_option == "USER_ENTERED"
        self.rows.extend(values)


def test_layout_is_created_once_with_locale_formulas():
    ws = FakeWorksheet(locale="uk_UA")
    sheet = VacancySheet(ws)
    assert sheet.ensure_layout() is True
    assert ws.rows[0][: len(HEADER)] == HEADER
    assert ";" in ws.rows[0][-1]
    kinds = [next(iter(r)) for r in ws.spreadsheet.requests]
    assert kinds == ["setDataValidation"] + ["addConditionalFormatRule"] * 3
    dropdown = ws.spreadsheet.requests[0]["setDataValidation"]["rule"]["condition"]["values"]
    assert [v["userEnteredValue"] for v in dropdown] == STATUSES

    assert sheet.ensure_layout() is False
    assert len(ws.spreadsheet.requests) == 4


def test_foreign_header_is_not_overwritten():
    ws = FakeWorksheet(rows=[["Company", "Salary"]])
    with pytest.raises(ValueError, match="different header"):
        VacancySheet(ws).ensure_layout()


def test_append_adds_only_new_rows_and_keeps_existing_ones():
    existing = ["2026-10-01", "2026-09-30", "Old", "IT", "https://x/old", "Applied", "2026-10-02", "my note"]
    ws = FakeWorksheet(rows=[HEADER, existing])
    sheet = VacancySheet(ws)
    assert sheet.known_links() == {"https://x/old"}

    new = filters.select([vacancy("https://x/old"), vacancy("https://x/new")], [], [], sheet.known_links())
    assert sheet.append(new, found=date(2026, 10, 28)) == 1
    assert ws.rows[1] == existing
    assert ws.rows[2] == ["2026-10-28", "2026-10-01", "Python dev", "IT", "https://x/new", "New", "", ""]
    assert sheet.append([], found=date(2026, 10, 28)) == 0


# --- config -----------------------------------------------------------------

def test_example_config_loads():
    cfg = config.load(Path(__file__).parent.parent / "config.example.toml")
    assert cfg.feeds and cfg.worksheet == "Vacancies"
    assert cfg.credentials.name == "service_account.json"


def test_config_without_feeds_fails(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[sheet]\nspreadsheet_id = "x"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="at least one feed"):
        config.load(path)
