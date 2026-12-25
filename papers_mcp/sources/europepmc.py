# SPDX-License-Identifier: Apache-2.0

"""Europe PMC source — REST search API, keyless.

Life sciences in the broadest sense: MEDLINE/PubMed records, PMC full text,
Agricola, preprints (bioRxiv/medRxiv, source PPR) and patents. Carries
citation counts and full-text links, and is a superset of PubMed coverage.
No public reference/citation graph via this endpoint.
"""

import re

import requests

from .base import DEFAULT_HEADERS, PaperHit, Source

API_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

_JATS_TAG = re.compile(r"<[^>]+>")

_SORT_MAP = {
    "relevance": None,
    "citations": "CITED desc",
    "date": "P_PDATE_D desc",
}


def _strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    return re.sub(r"\s+", " ", _JATS_TAG.sub(" ", raw)).strip()


def _year(value) -> int | None:
    try:
        return int(str(value)[:4])
    except (TypeError, ValueError):
        return None


def _year_clause(year_from: int | None, year_to: int | None) -> str:
    return f"PUB_YEAR:[{year_from or 1800} TO {year_to or 3000}]"


def build_venue_clause(venue: str) -> str:
    """JOURNAL covers journal titles; PUBLISHER covers preprint servers."""
    clean = venue.replace('"', " ").strip()
    return f'(JOURNAL:"{clean}" OR PUBLISHER:"{clean}")'


class EuropePMCSource(Source):
    name = "europepmc"
    display_name = "Europe PMC"
    description = "Life-sciences literature and preprints (bioRxiv/medRxiv) via Europe PMC REST"
    coverage = ("40M+ life-science records: MEDLINE/PubMed, PMC full text, Agricola, "
                "preprints (bioRxiv/medRxiv) and patents, with citation counts")
    requires_key = False
    rate_limit = "No key; polite use ~5 req/s"

    def _query(self, query: str, limit: int, year_from: int | None,
               year_to: int | None, sort: str) -> list[dict]:
        params = {
            "query": query,
            "format": "json",
            "resultType": "core",
            "pageSize": max(1, min(limit, 100)),
        }
        sort_value = _SORT_MAP.get(sort)
        if sort_value:
            params["sort"] = sort_value
        resp = requests.get(API_URL, params=params, headers=DEFAULT_HEADERS, timeout=10)
        resp.raise_for_status()
        return resp.json().get("resultList", {}).get("result", []) or []

    def _parse_record(self, r: dict) -> PaperHit:
        source = str(r.get("source") or "")
        rec_id = str(r.get("id") or r.get("pmid") or r.get("doi") or "")
        pmid = r.get("pmid")
        pmcid = r.get("pmcid")
        doi = r.get("doi")

        authors = []
        for a in (r.get("authorList") or {}).get("author", []) or []:
            name = a.get("fullName") or a.get("collectiveName") or a.get("authorId")
            if not name:
                full = " ".join(x for x in (a.get("firstName"), a.get("lastName")) if x)
                name = full or None
            if name:
                authors.append(name)
        if not authors and r.get("authorString"):
            authors = [a.strip() for a in r["authorString"].rstrip(".").split(",") if a.strip()]

        publisher = (r.get("bookOrReportDetails") or {}).get("publisher") or ""
        venue = (r.get("journalTitle")
                 or ((r.get("journalInfo") or {}).get("journal") or {}).get("title")
                 or publisher
                 or ("Preprint" if source == "PPR" else ""))
        is_preprint = source == "PPR"
        open_access = (str(r.get("isOpenAccess") or "").upper() == "Y"
                       or str(r.get("hasPDF") or "").upper() == "Y"
                       or is_preprint)

        url = f"https://europepmc.org/article/{source}/{rec_id}" if source and rec_id else (
            f"https://doi.org/{doi}" if doi else "")
        pdf_url = None
        if pmcid:
            pdf_url = f"https://europepmc.org/articles/{pmcid}?pdf=render"
        elif is_preprint and doi:
            pdf_url = f"https://doi.org/{doi}"

        return PaperHit(
            source=self.name,
            id=rec_id,
            title=_strip_html(r.get("title")) or rec_id,
            authors=authors,
            year=_year(r.get("pubYear") or r.get("firstPublicationDate")),
            venue=venue,
            abstract=_strip_html(r.get("abstractText")),
            doi=doi,
            url=url,
            pdf_url=pdf_url,
            citations_count=r.get("citedByCount"),
            open_access=open_access,
            type="preprint" if is_preprint else "journal-article",
            extra={"pmid": pmid, "pmcid": pmcid, "europepmc_source": source},
        )

    def search(self, query: str, limit: int = 10, year_from: int | None = None,
               year_to: int | None = None, sort: str = "relevance",
               open_access_only: bool = False,
               venue: str | None = None) -> list[PaperHit]:
        q = query
        clauses = []
        if year_from or year_to:
            clauses.append(_year_clause(year_from, year_to))
        if venue:
            clauses.append(build_venue_clause(venue))
        if open_access_only:
            clauses.append("OPEN_ACCESS:y")
        if clauses:
            q = f"({query}) AND " + " AND ".join(clauses)
        hits = [self._parse_record(r) for r in self._query(q, limit, year_from, year_to, sort)]
        return hits[:limit]

    def get(self, identifier: str, id_type: str = "auto") -> PaperHit | None:
        ident = (identifier or "").strip()
        low = ident.lower()
        if low.startswith("pmid:"):
            ident, id_type = ident[5:].strip(), "pmid"
        elif low.startswith("pmcid:"):
            ident, id_type = ident[6:].strip(), "pmcid"
        elif low.startswith("https://europepmc.org/article/"):
            parts = ident.rstrip("/").rsplit("/", 2)
            if len(parts) == 3:
                id_type = "europepmc"
                ident = parts[-1]

        if id_type == "doi" or ident.lower().startswith(("https://doi.org/", "doi:")) or ident.startswith("10."):
            clean = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)", "", ident, flags=re.I).strip()
            if not clean.startswith("10."):
                return None
            query = f'DOI:"{clean}"'
        elif id_type == "pmid" or ident.isdigit():
            query = f"EXT_ID:{ident} AND SRC:MED"
        elif id_type == "pmcid" or ident.upper().startswith("PMC"):
            query = f"PMCID:{ident.upper()}"
        else:
            query = f"EXT_ID:{ident}"

        rows = self._query(query, 1, None, None, "relevance")
        return self._parse_record(rows[0]) if rows else None
