# SPDX-License-Identifier: Apache-2.0

"""DOAJ source — Directory of Open Access Journals, keyless.

/api/search/articles searches open-access journal articles only (DOAJ vetted
journals). Venue filtering uses `bibjson.journal.title:`. No citation counts.
"""

import re
from urllib.parse import quote

import requests

from .base import DEFAULT_HEADERS, PaperHit, Source

API_URL = "https://doaj.org/api/search/articles"
ARTICLE_URL = "https://doaj.org/api/articles"

_JATS_TAG = re.compile(r"<[^>]+>")


def _strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    return re.sub(r"\s+", " ", _JATS_TAG.sub(" ", raw)).strip()


def _year(bib: dict) -> int | None:
    raw = str(bib.get("year") or "")
    return int(raw[:4]) if raw[:4].isdigit() else None


class DOAJSource(Source):
    name = "doaj"
    display_name = "DOAJ"
    description = "Directory of Open Access Journals: vetted open-access journal articles only"
    coverage = "Open-access journal articles from DOAJ-vetted journals (20k+ journals, all disciplines)"
    requires_key = False
    rate_limit = "1 req/s (DOAJ API; no key)"

    def _parse_article(self, row: dict) -> PaperHit:
        bib = row.get("bibjson") or {}
        journal = bib.get("journal") or {}
        doi = next((i.get("id") for i in bib.get("identifier") or []
                    if str(i.get("type", "")).lower() == "doi"), None)
        links = bib.get("link") or []
        url = next((l.get("url") for l in links if l.get("type") == "fulltext"), None)
        pdf_url = next((l.get("url") for l in links
                        if l.get("type") == "fulltext" and "pdf" in str(l.get("content_type", "")).lower()),
                       None)
        authors = [a.get("name", "") for a in bib.get("author") or []]
        authors = [a for a in authors if a]
        doaj_id = row.get("id") or ""
        return PaperHit(
            source=self.name,
            id=doi or doaj_id,
            title=bib.get("title") or doi or doaj_id,
            authors=authors,
            year=_year(bib),
            venue=journal.get("title") or "",
            abstract=_strip_html(bib.get("abstract")),
            doi=doi,
            url=url or f"https://doaj.org/article/{doaj_id}",
            pdf_url=pdf_url,
            citations_count=None,
            open_access=True,
            type="journal-article",
            extra={"doaj_id": doaj_id, "publisher": journal.get("publisher", ""),
                   "issns": journal.get("issns") or []},
        )

    def search(self, query: str, limit: int = 10, year_from: int | None = None,
               year_to: int | None = None, sort: str = "relevance",
               open_access_only: bool = False,
               venue: str | None = None) -> list[PaperHit]:
        q = query
        clauses = []
        if year_from or year_to:
            clauses.append(f"bibjson.year:[{year_from or 1800} TO {year_to or 3000}]")
        if venue:
            clauses.append(f'bibjson.journal.title:"{venue.replace(chr(34), " ").strip()}"')
        if clauses:
            q = f"({query}) AND " + " AND ".join(clauses)
        params = {"pageSize": max(1, min(limit, 100))}
        if sort == "date":
            params["sort"] = "created_date:desc"
        resp = requests.get(f"{API_URL}/{quote(q, safe='')}", params=params,
                            headers=DEFAULT_HEADERS, timeout=10)
        resp.raise_for_status()
        rows = resp.json().get("results") or []
        return [self._parse_article(r) for r in rows][:limit]

    def get(self, identifier: str, id_type: str = "auto") -> PaperHit | None:
        ident = (identifier or "").strip()
        if id_type == "doaj" or (ident and not ident.startswith("10.") and not ident.lower().startswith(
                ("https://doi.org/", "doi:"))):
            try:
                resp = requests.get(f"{ARTICLE_URL}/{ident}", headers=DEFAULT_HEADERS, timeout=10)
                resp.raise_for_status()
                data = resp.json()
                return self._parse_article(data) if data else None
            except (requests.RequestException, ValueError):
                return None
        doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)", "", ident, flags=re.I).strip()
        if not doi.startswith("10."):
            return None
        query = f'bibjson.identifier.id:"{doi}"'
        try:
            resp = requests.get(f"{API_URL}/{quote(query, safe='')}",
                                params={"pageSize": 1}, headers=DEFAULT_HEADERS, timeout=10)
            resp.raise_for_status()
        except requests.RequestException:
            return None
        rows = resp.json().get("results") or []
        return self._parse_article(rows[0]) if rows else None
