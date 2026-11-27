"""Read and validate config.toml."""

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    feeds: list[str]
    include: list[str]
    exclude: list[str]
    spreadsheet_id: str
    worksheet: str
    credentials: Path


def load(path: Path) -> Config:
    with path.open("rb") as f:
        raw = tomllib.load(f)

    feeds = raw.get("feeds", {}).get("urls", [])
    if not feeds:
        raise ValueError(f"{path}: [feeds] urls must list at least one feed")
    for url in feeds:
        if not url.startswith(("http://", "https://")):
            raise ValueError(f"{path}: feed is not a URL: {url!r}")

    filters = raw.get("filters", {})
    sheet = raw.get("sheet", {})
    if "spreadsheet_id" not in sheet:
        raise ValueError(f"{path}: [sheet] spreadsheet_id is required")

    return Config(
        feeds=feeds,
        include=filters.get("include", []),
        exclude=filters.get("exclude", []),
        spreadsheet_id=sheet["spreadsheet_id"],
        worksheet=sheet.get("worksheet", "Vacancies"),
        credentials=path.parent / sheet.get("credentials", "service_account.json"),
    )
