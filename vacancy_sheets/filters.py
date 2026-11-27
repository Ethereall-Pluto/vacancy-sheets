"""Pure decision logic: which vacancies go into the sheet."""

from collections.abc import Iterable

from .feed import Vacancy


def matches(vacancy: Vacancy, words: Iterable[str]) -> bool:
    haystack = f"{vacancy.title} {vacancy.description}".casefold()
    return any(word.casefold() in haystack for word in words)


def select(
    vacancies: Iterable[Vacancy],
    include: list[str],
    exclude: list[str],
    known_links: set[str],
) -> list[Vacancy]:
    """Keep vacancies that mention an include word, no stop word, and are new.

    Stop words win over include words. A link already in the sheet, or seen
    earlier in this run (overlapping feeds), is skipped.
    """
    seen = set(known_links)
    selected = []
    for vacancy in vacancies:
        if vacancy.link in seen:
            continue
        seen.add(vacancy.link)
        if matches(vacancy, exclude):
            continue
        if include and not matches(vacancy, include):
            continue
        selected.append(vacancy)
    return selected
