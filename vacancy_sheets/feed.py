"""Download an RSS feed and turn its items into Vacancy objects."""

import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date
from email.utils import parsedate_to_datetime

USER_AGENT = "vacancy-sheets/0.1 (+https://github.com/Ethereall-Pluto/vacancy-sheets)"


@dataclass(frozen=True)
class Vacancy:
    title: str
    link: str
    description: str
    category: str
    posted: date | None


def fetch(url: str, timeout: float = 20) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8")


def parse(xml_text: str) -> list[Vacancy]:
    root = ET.fromstring(xml_text)
    return [_vacancy(item) for item in root.iter("item")]


def _vacancy(item: ET.Element) -> Vacancy:
    link = _text(item, "link")
    if not link:
        raise ValueError(f"RSS item without a link: {_text(item, 'title')!r}")
    return Vacancy(
        title=_text(item, "title"),
        link=link,
        description=plain_text(_text(item, "description")),
        category=_text(item, "category"),
        posted=_date(_text(item, "pubDate")),
    )


def _text(item: ET.Element, tag: str) -> str:
    return (item.findtext(tag) or "").strip()


def _date(value: str) -> date | None:
    return parsedate_to_datetime(value).date() if value else None


def plain_text(markup: str) -> str:
    """HTML description -> readable text on one line."""
    without_tags = re.sub(r"<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(without_tags)).strip()
