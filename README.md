# Vacancy Sheets

[![CI](https://github.com/Ethereall-Pluto/vacancy-sheets/actions/workflows/ci.yml/badge.svg)](https://github.com/Ethereall-Pluto/vacancy-sheets/actions/workflows/ci.yml)

Collects new job postings from RSS feeds (any Djinni search) into a Google Sheet, filtered by your
keywords and stop words. The sheet stays yours: you set the status and notes by hand, the script only
adds new rows, and formulas tell you what to do next.

I built it for my own job search: instead of scrolling Djinni every day, I run one command and get
only the new, relevant vacancies in a table I already use.

**Stack:** Python, gspread (Google Sheets API), Babel, pytest, GitHub Actions.

## What the sheet looks like

| Found | Posted | Title | Category | Link | Status | Applied on | Notes | Days since posted | Next step |
|---|---|---|---|---|---|---|---|---|---|
| 2026-10-28 | 2026-10-26 | Junior CAD Drafter | Engineering / CAD Design | djinni.co/jobs/… | Applied ▾ | 2026-10-20 | | 2 | **Follow up** |
| 2026-10-28 | 2026-10-28 | Office Administrator | HR | djinni.co/jobs/… | New ▾ | | | 0 | Decide |

- **Status** is a dropdown: New, Applied, Interview, Offer, Rejected, Skipped.
- **Days since posted** and **Next step** are one `ARRAYFORMULA` each in the header row, so they work for every row, including rows you add by hand. "Follow up" appears 7 days after the date in *Applied on* if the status is still Applied.
- Rows are highlighted: red when a follow-up is due, green on an offer, grey when rejected or skipped.

## How it works

```
RSS feeds ──► feed.parse ──► filters.select ──► VacancySheet.append ──► Google Sheet
                              (keywords, stop words, already in sheet)
```

| Module | Responsibility |
|---|---|
| `feed.py` | Downloads a feed and turns each `<item>` into a `Vacancy`; HTML descriptions become plain text. |
| `filters.py` | Pure decision logic: include words, stop words, duplicates across feeds and against the sheet. |
| `sheet.py` | Everything Google Sheets: header, formulas, dropdown, highlighting, appending rows. |
| `config.py` | Reads and validates `config.toml`. |

Design decisions:

- **Idempotent.** The link is the identity of a vacancy. Running the script twice, or with overlapping feeds, never adds a row twice, and never touches rows that are already there, so your statuses and notes are safe.
- **Formulas follow the sheet's locale.** Google Sheets parses formulas, including API input, in the spreadsheet's locale. In comma-decimal locales (uk_UA, de_DE…) arguments are separated by `;` and `=SUM(1,2)` means 1.2. The script reads the locale and builds formulas with the right separator. Found by testing in a real uk_UA sheet, where the comma version showed `#ERROR!`.
- **Stop words beat include words.** "Python is a plus" in a cold-calling job still rejects it.
- **Sheets code is behind one class.** Tests pass a fake worksheet with the same methods, so the suite runs offline in under a second.

## Setup

1. **Google side** (once):
   1. In [Google Cloud Console](https://console.cloud.google.com/) create a project and enable the **Google Sheets API**.
   2. Create a **service account**, add a JSON key and save it next to your config as `service_account.json`.
   3. Open your Google Sheet and **share it** with the service account's email (it ends with `iam.gserviceaccount.com`) as Editor.
2. **Config:** copy `config.example.toml` to `config.toml`, paste the spreadsheet ID (the long part of the sheet URL), and set your feeds, keywords and stop words. Any Djinni search becomes a feed: set the filters on djinni.co/jobs/ and add `rss/` after `/jobs/` in the URL.
3. **Run:**

```bash
pip install -r requirements.txt
python -m vacancy_sheets config.toml --dry-run   # see what would be added, without Google
python -m vacancy_sheets config.toml             # add new vacancies to the sheet
```

To run it daily, add the second command to cron or Windows Task Scheduler.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

GitHub Actions runs the tests on Python 3.11 and 3.12, then does a dry run against the live Djinni feeds
from the example config.

Requires Python 3.11+ (uses `tomllib`).
