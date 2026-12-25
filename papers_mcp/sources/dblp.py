# SPDX-License-Identifier: Apache-2.0

"""DBLP source — computer-science bibliography, keyless.

dblp.org/search/publ/api covers CS conference proceedings (NeurIPS, ICML,
ICLR, CVPR, ACL, ...) and journals. No abstracts or citation counts; venue
filtering uses DBLP's `venue:<name>:` query prefix.

DBLP sits behind an Anubis bot-check (HTTP 202 + `refresh` header to a
pass-challenge URL). The adapter transparently follows that hop once per
session and reuses the auth cookie.
"""

import html
import re
import threading
import time
import xml.etree.ElementTree as ET

import requests

from .base import DEFAULT_HEADERS, PaperHit, Source, UnavailableError

API_URL = "https://dblp.org/search/publ/api"
BASE_URL = "https://dblp.org"
REC_URL = "https://dblp.org/rec"

_DOI_IN_EE = re.compile(r"10\.\d{4,9}/[^\s<>\"']+")
_META_REFRESH_RE = re.compile(
    r'http-equiv=["\']refresh["\'][^>]*content=["\']\s*(\d+)?\s*;?\s*url=([^"\']+)',
    re.IGNORECASE)


class DBLPSource(Source):
    name = "dblp"
    display_name = "DBLP"
    description = "Computer-science bibliography: conference proceedings (NeurIPS, ICML, ICLR, CVPR, ACL) and journals"
    coverage = "7M+ CS publications incl. NeurIPS/ICML/ICLR/CVPR/ACL proceedings; metadata only (no abstracts or citation counts)"
    requires_key = False
    rate_limit = "~1 req/s (DBLP API); Anubis bot-check passed automatically once per session"

    def __init__(self):
        self._session = requests.Session()
        self._lock = threading.Lock()

    def _pass_anubis(self, resp) -> bool:
        """Follow the metarefresh challenge (wait, then hit pass-challenge).
        The server sends a `refresh` header on some connections and only a
        `<meta http-equiv="refresh">` in the body on others."""
        refresh = resp.headers.get("refresh") or resp.headers.get("Refresh") or ""
        target, delay = None, 2
        m = re.search(r"url=(.+)", refresh)
        if m:
            target = m.group(1).strip()
            d = re.match(r"\s*(\d+)", refresh)
            if d:
                delay = int(d.group(1))
        if not target:
            mm = _META_REFRESH_RE.search(resp.text)
            if mm:
                delay = int(mm.group(1)) if mm.group(1) else 2
                target = html.unescape(mm.group(2)).strip()
        if not target:
            return False
        time.sleep(min(delay, 3))
        try:
            self._session.get(BASE_URL + target, headers=DEFAULT_HEADERS, timeout=10)
        except requests.RequestException:
            return False
        return True

    def _request(self, url: str, params: dict | None = None) -> requests.Response:
        with self._lock:
            resp = self._session.get(url, params=params,
                                     headers=DEFAULT_HEADERS, timeout=10)
            if resp.status_code == 202 and "anubis" in resp.text.lower():
                if self._pass_anubis(resp):
                    resp = self._session.get(url, params=params,
                                             headers=DEFAULT_HEADERS, timeout=10)
        if resp.status_code == 202:
            raise UnavailableError("dblp returned its bot-challenge page; retry later")
        resp.raise_for_status()
        return resp

    def _get(self, params: dict) -> dict:
        resp = self._request(API_URL, params)
        try:
            return resp.json()
        except ValueError as e:
            raise UnavailableError(f"dblp returned a non-JSON response: {str(e)[:80]}")

    def _parse_info(self, info: dict) -> PaperHit:
        key = str(info.get("key") or info.get("title") or "")
        ee = info.get("ee") or ""
        if isinstance(ee, list):
            ee = ee[0] if ee else ""
        doi_match = _DOI_IN_EE.search(str(ee))
        doi = doi_match.group(0).rstrip(".,;)") if doi_match else None

        authors_raw = (info.get("authors") or {}).get("author")
        if isinstance(authors_raw, dict):
            authors_raw = [authors_raw]
        authors = []
        for a in authors_raw or []:
            name = a.get("text") if isinstance(a, dict) else str(a)
            if name:
                # DBLP disambiguates homonyms with a trailing 4-digit suffix ("Michael Hahn 0001")
                authors.append(re.sub(r"\s+\d{4}$", "", name))

        venue = info.get("venue")
        if isinstance(venue, list):
            venue = ", ".join(str(v) for v in venue if v)
        pub_type = str(info.get("type") or "paper")
        if pub_type == "Conference and Workshop Papers":
            hit_type = "conference-paper"
        elif pub_type == "Journal Articles":
            hit_type = "journal-article"
        elif "Parts in Books" in pub_type or pub_type == "Books and Theses":
            hit_type = "book-chapter"
        else:
            hit_type = "paper"

        year = info.get("year")
        access = info.get("access")
        return PaperHit(
            source=self.name,
            id=key,
            title=str(info.get("title") or key).rstrip("."),
            authors=authors,
            year=int(year) if str(year or "").isdigit() else None,
            venue=str(venue or ""),
            abstract="",
            doi=doi,
            url=str(info.get("url") or (f"{BASE_URL}/rec/{key}" if key else "")),
            pdf_url=str(ee) if str(ee).lower().endswith(".pdf") else None,
            citations_count=None,
            open_access=(access == "open") if access else None,
            type=hit_type,
            extra={"dblp_key": key, "ee": ee, "dblp_type": pub_type},
        )

    def search(self, query: str, limit: int = 10, year_from: int | None = None,
               year_to: int | None = None, sort: str = "relevance",
               open_access_only: bool = False,
               venue: str | None = None) -> list[PaperHit]:
        q = query.strip()
        if venue:
            q = f"venue:{venue.strip()}: {q}"
        data = self._get({"q": q, "format": "json", "h": max(1, min(limit * 2, 100))})
        hits_obj = (data.get("result") or {}).get("hits") or {}
        raw_hits = hits_obj.get("hit") or []
        if isinstance(raw_hits, dict):
            raw_hits = [raw_hits]
        hits = [self._parse_info(h.get("info") or {}) for h in raw_hits]
        if year_from or year_to:
            hits = [h for h in hits if h.year and
                    (not year_from or h.year >= year_from) and
                    (not year_to or h.year <= year_to)]
        if open_access_only:
            hits = [h for h in hits if h.open_access]
        if sort == "date":
            hits.sort(key=lambda h: h.year or 0, reverse=True)
        return hits[:limit]

    def _parse_record_xml(self, key: str, xml_text: str) -> PaperHit | None:
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return None
        rec = root if root.tag not in ("dblp", "r") else (root[0] if len(root) else None)
        if rec is None:
            return None
        tag = rec.tag
        title = "".join(rec.findtext("title") or "").strip()
        year = (rec.findtext("year") or "").strip()
        authors = ["".join(a.itertext()).strip()
                   for a in rec.findall("author") if "".join(a.itertext()).strip()]
        venue = (rec.findtext("booktitle") or rec.findtext("journal")
                 or rec.findtext("publisher") or rec.findtext("school") or "").strip()
        ee = (rec.findtext("ee") or "").strip()
        doi_match = _DOI_IN_EE.search(ee)
        doi = doi_match.group(0).rstrip(".,;)") if doi_match else None
        type_map = {
            "article": "journal-article", "inproceedings": "conference-paper",
            "incollection": "book-chapter", "book": "book",
            "phdthesis": "thesis", "mastersthesis": "thesis",
            "proceedings": "proceedings", "data": "dataset",
        }
        return PaperHit(
            source=self.name,
            id=key,
            title=title or key,
            authors=authors,
            year=int(year) if year.isdigit() else None,
            venue=venue,
            abstract="",
            doi=doi,
            url=f"{BASE_URL}/rec/{key}.html",
            pdf_url=ee if ee.lower().endswith(".pdf") else None,
            citations_count=None,
            open_access=None,
            type=type_map.get(tag, "paper"),
            extra={"dblp_key": key, "ee": ee, "dblp_type": tag},
        )

    def get(self, identifier: str, id_type: str = "auto") -> PaperHit | None:
        key = (identifier or "").strip()
        for prefix in ("dblp:", "https://dblp.org/rec/", "http://dblp.org/rec/"):
            if key.lower().startswith(prefix):
                key = key[len(prefix):]
        for suffix in (".html", ".xml", "/"):
            if key.endswith(suffix):
                key = key[:-len(suffix)]
        if not key:
            return None
        try:
            resp = self._request(f"{REC_URL}/{key}.xml")
            hit = self._parse_record_xml(key, resp.text)
            if hit:
                return hit
        except (requests.RequestException, UnavailableError):
            pass
        data = self._get({"q": key, "format": "json", "h": 10})
        hits_obj = (data.get("result") or {}).get("hits") or {}
        raw_hits = hits_obj.get("hit") or []
        if isinstance(raw_hits, dict):
            raw_hits = [raw_hits]
        for h in raw_hits:
            info = h.get("info") or {}
            if str(info.get("key") or "") == key:
                return self._parse_info(info)
        return None
