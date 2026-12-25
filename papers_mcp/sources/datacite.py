# SPDX-License-Identifier: Apache-2.0

"""DataCite source — DOIs for datasets, software, and other research outputs.

api.datacite.org is keyless. Covers repositories (Zenodo, Dryad, Figshare,
ICPSR, institutional repositories, ...) beyond the journal/proceedings DOI
registry in Crossref.
"""

import re

import requests

from .base import DEFAULT_HEADERS, PaperHit, Source

API_URL = "https://api.datacite.org/dois"

_JATS_TAG = re.compile(r"<[^>]+>")

_SORT_MAP = {
    "relevance": None,
    "citations": "citation-count:desc",
    "date": "published:desc",
}

_TYPE_MAP = {
    "dataset": "dataset",
    "software": "software",
    "text": "text",
    "image": "image",
    "audiovisual": "media",
    "collection": "collection",
    "book": "book",
    "bookchapter": "book-chapter",
    "conferencepaper": "conference-paper",
    "journalarticle": "journal-article",
    "preprint": "preprint",
    "report": "report",
    "dissertation": "thesis",
    "datapaper": "data-paper",
}


def _strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    return re.sub(r"\s+", " ", _JATS_TAG.sub(" ", raw)).strip()


class DataCiteSource(Source):
    name = "datacite"
    display_name = "DataCite"
    description = "Dataset and research-output DOIs from repositories (Zenodo, Dryad, Figshare, ...)"
    coverage = "Datasets, software, text and other DOI outputs deposited with DataCite (Zenodo, Dryad, Figshare, institutional repositories)"
    requires_key = False
    rate_limit = "No key; polite use ~1 req/s"

    def _parse(self, attrs: dict) -> PaperHit:
        doi = attrs.get("doi") or ""
        titles = attrs.get("titles") or []
        title = titles[0].get("title") if titles else ""
        creators = attrs.get("creators") or []
        authors = []
        for c in creators:
            name = c.get("name") or " ".join(
                x for x in (c.get("givenName"), c.get("familyName")) if x)
            if name:
                authors.append(name)
        abstract = next((_strip_html(d.get("description")) for d in attrs.get("descriptions") or []
                         if str(d.get("descriptionType", "")).lower() == "abstract"), "")
        if not abstract:
            abstract = next((_strip_html(d.get("description")) for d in attrs.get("descriptions") or []
                             if d.get("description")), "")
        container = attrs.get("container") or {}
        venue = container.get("title") or attrs.get("publisher") or ""
        rtype = (attrs.get("types") or {}).get("resourceTypeGeneral") or ""
        hit_type = _TYPE_MAP.get(str(rtype).lower(), "dataset" if rtype else "paper")
        year = attrs.get("publicationYear")
        content_url = attrs.get("contentUrl") or ""
        return PaperHit(
            source=self.name,
            id=doi,
            title=title or doi,
            authors=authors,
            year=int(year) if str(year or "").isdigit() else None,
            venue=venue,
            abstract=abstract,
            doi=doi or None,
            url=attrs.get("url") or (f"https://doi.org/{doi}" if doi else ""),
            pdf_url=content_url if str(content_url).lower().split("?")[0].endswith(".pdf") else None,
            citations_count=attrs.get("citationCount"),
            open_access=None,
            type=hit_type,
            extra={"publisher": attrs.get("publisher", ""),
                   "resource_type": rtype,
                   "subjects": [s.get("subject") for s in attrs.get("subjects") or []
                                if s.get("subject")][:5]},
        )

    def search(self, query: str, limit: int = 10, year_from: int | None = None,
               year_to: int | None = None, sort: str = "relevance",
               open_access_only: bool = False,
               venue: str | None = None) -> list[PaperHit]:
        params = {"query": query, "page[size]": max(1, min(limit * 2, 100))}
        if year_from and year_to and year_from == year_to:
            params["published"] = year_from
        if _SORT_MAP.get(sort):
            params["sort"] = _SORT_MAP[sort]
        resp = requests.get(API_URL, params=params, headers=DEFAULT_HEADERS, timeout=10)
        resp.raise_for_status()
        rows = resp.json().get("data") or []
        hits = [self._parse(r.get("attributes") or {}) for r in rows]
        if year_from or year_to:
            hits = [h for h in hits if h.year and
                    (not year_from or h.year >= year_from) and
                    (not year_to or h.year <= year_to)]
        if venue:
            needle = venue.lower()
            hits = [h for h in hits
                    if needle in h.venue.lower() or needle in str(h.extra.get("publisher", "")).lower()]
        if open_access_only:
            hits = [h for h in hits if h.url]
        return hits[:limit]

    def get(self, identifier: str, id_type: str = "auto") -> PaperHit | None:
        doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)", "", (identifier or "").strip(),
                     flags=re.I)
        if not doi.startswith("10."):
            return None
        try:
            resp = requests.get(f"{API_URL}/{doi}", headers=DEFAULT_HEADERS, timeout=10)
            resp.raise_for_status()
        except requests.RequestException:
            return None
        data = resp.json().get("data") or {}
        attrs = data.get("attributes")
        return self._parse(attrs) if attrs else None
