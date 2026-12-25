# SPDX-License-Identifier: Apache-2.0

"""bioRxiv / medRxiv source — preprints only, keyless.

api.biorxiv.org has no keyword-search endpoint (only date-interval and DOI
lookups), so keyword discovery is routed through Europe PMC's preprint index
(SRC:PPR + PUBLISHER filter) and DOI resolution hits api.biorxiv.org directly.
"""

import requests

from .base import DEFAULT_HEADERS, PaperHit, Source
from .europepmc import EuropePMCSource, _year_clause

API_URL = "https://api.biorxiv.org/details"

_PUBLISHERS = ("bioRxiv", "medRxiv")


def _parse_authors(raw: str) -> list[str]:
    if not raw:
        return []
    return [a.strip() for a in raw.split(";") if a.strip()]


class BioRxivSource(Source):
    name = "biorxiv"
    display_name = "bioRxiv / medRxiv"
    description = "bioRxiv and medRxiv life-science preprints (DOI metadata direct; keyword search via Europe PMC preprint index)"
    coverage = ("bioRxiv + medRxiv preprints: direct DOI metadata from api.biorxiv.org, "
                "preprint-only keyword search via Europe PMC (SRC:PPR)")
    requires_key = False
    rate_limit = "api.biorxiv.org: ~1 req/2s; search runs through Europe PMC"

    def __init__(self):
        self._epmc = EuropePMCSource()

    def _details(self, server: str, doi: str) -> dict | None:
        resp = requests.get(f"{API_URL}/{server}/{doi}", headers=DEFAULT_HEADERS, timeout=10)
        resp.raise_for_status()
        rows = resp.json().get("collection") or []
        return rows[0] if rows else None

    def _parse_detail(self, row: dict, server: str = "biorxiv") -> PaperHit:
        doi = row.get("doi") or ""
        label = "medRxiv" if server == "medrxiv" else "bioRxiv"
        version = row.get("version") or "1"
        landing = f"https://www.{server}.org/content/{doi}v{version}"
        date = str(row.get("date") or "")
        return PaperHit(
            source=self.name,
            id=doi,
            title=row.get("title") or doi,
            authors=_parse_authors(row.get("authors") or ""),
            year=int(date[:4]) if date[:4].isdigit() else None,
            venue=label,
            abstract=row.get("abstract") or "",
            doi=doi or None,
            url=landing,
            pdf_url=f"{landing}.full.pdf",
            citations_count=None,
            open_access=True,
            type="preprint",
            extra={"category": row.get("category"), "license": row.get("license"),
                   "published": row.get("published"), "version": version,
                   "server": label},
        )

    def search(self, query: str, limit: int = 10, year_from: int | None = None,
               year_to: int | None = None, sort: str = "relevance",
               open_access_only: bool = False,
               venue: str | None = None) -> list[PaperHit]:
        publisher = venue if venue and venue.lower() in ("biorxiv", "medrxiv") else None
        pubs = f'PUBLISHER:"{publisher}"' if publisher else \
            f'(PUBLISHER:"{_PUBLISHERS[0]}" OR PUBLISHER:"{_PUBLISHERS[1]}")'
        clauses = ["SRC:PPR", pubs]
        if year_from or year_to:
            clauses.append(_year_clause(year_from, year_to))
        epmc_query = f"({query}) AND " + " AND ".join(clauses)
        rows = self._epmc._query(epmc_query, limit, year_from, year_to, sort)
        hits = []
        for r in rows:
            hit = self._epmc._parse_record(r)
            hit.source = self.name
            hit.type = "preprint"
            if hit.doi:
                hit.id = hit.doi
            hits.append(hit)
        return hits[:limit]

    def get(self, identifier: str, id_type: str = "auto") -> PaperHit | None:
        doi = (identifier or "").strip()
        for prefix in ("https://doi.org/", "http://dx.doi.org/", "doi:"):
            if doi.lower().startswith(prefix):
                doi = doi[len(prefix):]
        if not doi.startswith("10."):
            return None
        for server in ("biorxiv", "medrxiv"):
            try:
                row = self._details(server, doi)
            except requests.RequestException:
                row = None
            if row:
                return self._parse_detail(row, server)
        return None
