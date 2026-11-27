"""python -m vacancy_sheets config.toml [--dry-run]"""

import argparse
import sys
from datetime import date
from pathlib import Path

from . import config as config_module
from . import feed, filters


def collect(urls: list[str]) -> list[feed.Vacancy]:
    vacancies = []
    for url in urls:
        items = feed.parse(feed.fetch(url))
        print(f"{len(items):3d} items  {url}")
        vacancies.extend(items)
    return vacancies


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vacancy_sheets", description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--dry-run", action="store_true",
                        help="print what would be added; do not touch Google Sheets")
    args = parser.parse_args(argv)

    config = config_module.load(args.config)
    vacancies = collect(config.feeds)

    if args.dry_run:
        selected = filters.select(vacancies, config.include, config.exclude, known_links=set())
        for v in selected:
            print(f"+ {v.title} | {v.category} | {v.link}")
        print(f"{len(selected)} of {len(vacancies)} would be added (dry run)")
        return 0

    import gspread  # only needed for a real run

    from .sheet import VacancySheet

    client = gspread.service_account(filename=str(config.credentials))
    worksheet = client.open_by_key(config.spreadsheet_id).worksheet(config.worksheet)
    sheet = VacancySheet(worksheet)
    if sheet.ensure_layout():
        print("Created header, formulas, dropdown and highlighting")
    selected = filters.select(vacancies, config.include, config.exclude, sheet.known_links())
    added = sheet.append(selected, found=date.today())
    print(f"Added {added} new vacancies")
    return 0


if __name__ == "__main__":
    sys.exit(main())
