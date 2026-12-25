# SPDX-License-Identifier: Apache-2.0

"""Keyless-source adapters: Europe PMC, bioRxiv/medRxiv, DBLP, DOAJ, DataCite.
Parsing is pure-function tested; search/get flows use mocked HTTP."""

import json

import pytest
import requests

from papers_mcp.sources import (
    SOURCES,
    get_paper,
    get_source,
    guess_id_type,
    list_sources,
    normalize_id_type,
    normalize_source_name,
    search_all,
)
from papers_mcp.sources import biorxiv as biorxiv_mod
from papers_mcp.sources import datacite as datacite_mod
from papers_mcp.sources import dblp as dblp_mod
from papers_mcp.sources import doaj as doaj_mod
from papers_mcp.sources import europepmc as epmc_mod
from papers_mcp.sources.biorxiv import BioRxivSource
from papers_mcp.sources.datacite import DataCiteSource
from papers_mcp.sources.dblp import DBLPSource
from papers_mcp.sources.doaj import DOAJSource
from papers_mcp.sources.europepmc import EuropePMCSource
from papers_mcp.sources.base import PaperHit


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=None, headers=None):
        self.status_code = status_code
        self._payload = payload
        self.text = text if text is not None else json.dumps(payload or {})
        self.headers = headers or {}
        self.content = self.text.encode()

    def json(self):
        if self._payload is None:
            return json.loads(self.text)
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


# ---------------------------------------------------------------------------
# Europe PMC
# ---------------------------------------------------------------------------

EPMC_RECORD = {
    "id": "25516281", "source": "MED", "pmid": "25516281", "pmcid": "PMC4302049",
    "doi": "10.1186/s13059-014-0550-8",
    "title": "Moderated estimation of fold change and dispersion for RNA-seq data.",
    "authorList": {"author": [{"fullName": "Love MI"}, {"fullName": "Huber W"}]},
    "pubYear": "2014", "citedByCount": 87825,
    "journalInfo": {"journal": {"title": "Genome Biology"}},
    "abstractText": "In comparative high-throughput sequencing assays <b>we</b> model counts.",
    "isOpenAccess": "Y", "hasPDF": "Y",
}


class TestEuropePMC:
    def test_parse_record(self):
        hit = EuropePMCSource()._parse_record(EPMC_RECORD)
        assert hit.source == "europepmc"
        assert hit.id == "25516281"
        assert hit.doi == "10.1186/s13059-014-0550-8"
        assert hit.authors == ["Love MI", "Huber W"]
        assert hit.year == 2014
        assert hit.venue == "Genome Biology"
        assert hit.citations_count == 87825
        assert hit.open_access is True
        assert "<b>" not in hit.abstract
        assert hit.pdf_url == "https://europepmc.org/articles/PMC4302049?pdf=render"
        assert hit.url == "https://europepmc.org/article/MED/25516281"

    def test_parse_preprint_record(self):
        rec = {
            "id": "PPR1387846", "source": "PPR", "doi": "10.64898/2026.12.06.771744",
            "title": "GenomeSafeBench", "authorString": "Bhattacharjee U, Roy T",
            "pubYear": "2026", "bookOrReportDetails": {"publisher": "bioRxiv"},
            "abstractText": "Generative models.", "citedByCount": 0,
            "isOpenAccess": "N", "hasPDF": "N",
        }
        hit = EuropePMCSource()._parse_record(rec)
        assert hit.type == "preprint"
        assert hit.venue == "bioRxiv"
        assert hit.open_access is True
        assert hit.authors == ["Bhattacharjee U", "Roy T"]

    def test_search_builds_query_with_year_venue_oa(self, monkeypatch):
        seen = {}

        def fake_get(url, params=None, headers=None, timeout=None):
            seen["params"] = params
            return FakeResponse(payload={"resultList": {"result": [EPMC_RECORD]}})

        monkeypatch.setattr(epmc_mod.requests, "get", fake_get)
        hits = EuropePMCSource().search("CRISPR", limit=5, year_from=2020, year_to=2024,
                                        sort="citations", open_access_only=True,
                                        venue="Nature")
        q = seen["params"]["query"]
        assert "PUB_YEAR:[2020 TO 2024]" in q
        assert 'JOURNAL:"Nature"' in q
        assert "OPEN_ACCESS:y" in q
        assert seen["params"]["sort"] == "CITED desc"
        assert seen["params"]["resultType"] == "core"
        assert len(hits) == 1 and hits[0].doi == "10.1186/s13059-014-0550-8"

    @pytest.mark.parametrize("ident,id_type,expected", [
        ("10.1038/s41586-020-2649-2", "doi", 'DOI:"10.1038/s41586-020-2649-2"'),
        ("32513646", "pmid", "EXT_ID:32513646 AND SRC:MED"),
        ("PMC4302049", "pmcid", "PMCID:PMC4302049"),
    ])
    def test_get_builds_query(self, monkeypatch, ident, id_type, expected):
        seen = {}

        def fake_get(url, params=None, headers=None, timeout=None):
            seen["query"] = params["query"]
            return FakeResponse(payload={"resultList": {"result": [EPMC_RECORD]}})

        monkeypatch.setattr(epmc_mod.requests, "get", fake_get)
        hit = EuropePMCSource().get(ident, id_type)
        assert seen["query"] == expected
        assert hit is not None

    def test_get_returns_none_when_empty(self, monkeypatch):
        monkeypatch.setattr(epmc_mod.requests, "get",
                            lambda *a, **k: FakeResponse(payload={"resultList": {"result": []}}))
        assert EuropePMCSource().get("10.9999/nope", "doi") is None


# ---------------------------------------------------------------------------
# bioRxiv / medRxiv
# ---------------------------------------------------------------------------

BIORXIV_ROW = {
    "title": "Asparagine signals mitochondrial respiration",
    "authors": "Christofk, H. R.; Krall, A. S.",
    "doi": "10.1101/2020.03.17.995670", "date": "2020-03-18", "version": "2",
    "category": "cancer biology", "license": "cc_by", "abstract": "We show ...",
    "published": "10.1038/s41586-020-0000-0", "server": "bioRxiv",
}


class TestBioRxiv:
    def test_parse_detail(self):
        hit = BioRxivSource()._parse_detail(BIORXIV_ROW, "biorxiv")
        assert hit.source == "biorxiv"
        assert hit.id == "10.1101/2020.03.17.995670"
        assert hit.authors == ["Christofk, H. R.", "Krall, A. S."]
        assert hit.year == 2020
        assert hit.venue == "bioRxiv"
        assert hit.type == "preprint"
        assert hit.open_access is True
        assert hit.url == "https://www.biorxiv.org/content/10.1101/2020.03.17.995670v2"
        assert hit.pdf_url.endswith(".full.pdf")
        assert hit.extra["published"] == "10.1038/s41586-020-0000-0"

    def test_search_routes_through_europepmc_preprints(self, monkeypatch):
        seen = {}

        def fake_get(url, params=None, headers=None, timeout=None):
            seen["query"] = params["query"]
            return FakeResponse(payload={"resultList": {"result": [{
                "id": "PPR1387846", "source": "PPR", "doi": "10.64898/2026.12.06.771744",
                "title": "Bench", "authorString": "A B", "pubYear": "2026",
                "bookOrReportDetails": {"publisher": "bioRxiv"},
            }]}})

        monkeypatch.setattr(epmc_mod.requests, "get", fake_get)
        hits = BioRxivSource().search("folding", limit=3, venue="medRxiv")
        q = seen["query"]
        assert "SRC:PPR" in q
        assert 'PUBLISHER:"medRxiv"' in q
        assert hits[0].source == "biorxiv"
        assert hits[0].id == "10.64898/2026.12.06.771744"
        assert hits[0].type == "preprint"

    def test_get_tries_biorxiv_then_medrxiv(self, monkeypatch):
        calls = []

        def fake_get(url, headers=None, timeout=None):
            calls.append(url)
            if "medrxiv" in url:
                return FakeResponse(payload={"collection": [BIORXIV_ROW]})
            return FakeResponse(payload={"collection": []})

        monkeypatch.setattr(biorxiv_mod.requests, "get", fake_get)
        hit = BioRxivSource().get("10.1101/2020.03.17.995670", "doi")
        assert len(calls) == 2
        assert hit is not None and hit.venue == "medRxiv"

    def test_get_rejects_non_doi(self):
        assert BioRxivSource().get("not-a-doi", "auto") is None


# ---------------------------------------------------------------------------
# DBLP
# ---------------------------------------------------------------------------

DBLP_PAYLOAD = {"result": {"hits": {"@total": "674", "hit": [
    {"info": {
        "authors": {"author": [{"text": "Mayank Jobanputra"}, {"text": "Michael Hahn 0001"}]},
        "title": "Born a Transformer - Always a Transformer?",
        "venue": "NeurIPS", "year": "2025", "type": "Conference and Workshop Papers",
        "access": "open", "key": "conf/nips/JobanputraVSB00H25",
        "ee": "https://doi.org/10.5555/123456", "url": "https://dblp.org/rec/conf/nips/JobanputraVSB00H25",
    }},
]}}}

DBLP_XML = """<?xml version="1.0" encoding="US-ASCII"?>
<dblp>
<inproceedings key="conf/nips/YouWJCBGEWNWSCA25" mdate="2026-08-06">
<author>Chong You</author>
<author>Kan Wu</author>
<title>Spark Transformer: Reactivating Sparsity.</title>
<year>2025</year>
<booktitle>NeurIPS</booktitle>
<ee type="oa">http://papers.nips.cc/paper_files/paper/2025/hash/abc-Abstract-Conference.html</ee>
</inproceedings>
</dblp>"""


class TestDBLP:
    def test_parse_info(self):
        info = DBLP_PAYLOAD["result"]["hits"]["hit"][0]["info"]
        hit = DBLPSource()._parse_info(info)
        assert hit.id == "conf/nips/JobanputraVSB00H25"
        assert hit.title == "Born a Transformer - Always a Transformer?"
        assert hit.authors == ["Mayank Jobanputra", "Michael Hahn"]  # homonym suffix stripped
        assert hit.year == 2025
        assert hit.venue == "NeurIPS"
        assert hit.type == "conference-paper"
        assert hit.open_access is True
        assert hit.doi == "10.5555/123456"
        assert hit.abstract == ""
        assert hit.citations_count is None

    def test_search_venue_prefix_and_hits(self, monkeypatch):
        monkeypatch.setattr(dblp_mod.requests.Session, "get",
                            lambda self, url, params=None, headers=None, timeout=None:
                            FakeResponse(payload=DBLP_PAYLOAD))
        hits = DBLPSource().search("transformer", limit=5, venue="NeurIPS")
        assert hits[0].venue == "NeurIPS"
        assert hits[0].id == "conf/nips/JobanputraVSB00H25"

    def test_search_uses_venue_prefix(self, monkeypatch):
        seen = {}
        src = DBLPSource()
        monkeypatch.setattr(src, "_get", lambda params: (seen.update(params), DBLP_PAYLOAD)[1])
        src.search("attention", limit=3, venue="NeurIPS")
        assert seen["q"] == "venue:NeurIPS: attention"
        assert seen["format"] == "json"

    def test_search_year_postfilter_and_date_sort(self, monkeypatch):
        src = DBLPSource()
        monkeypatch.setattr(src, "_get", lambda params: DBLP_PAYLOAD)
        assert src.search("attention", limit=3, year_from=2026) == []
        assert len(src.search("attention", limit=3, year_to=2025, sort="date")) == 1

    def test_anubis_challenge_is_passed_once(self, monkeypatch):
        calls = []

        class FakeSession:
            def get(self, url, params=None, headers=None, timeout=None):
                calls.append(url)
                if "pass-challenge" in url:
                    return FakeResponse(payload={})
                if len([c for c in calls if "pass-challenge" not in c]) == 1:
                    body = ('<meta http-equiv="refresh" '
                            'content="2; url=/.within.website/x/cmd/anubis/api/pass-challenge?challenge=abc&amp;id=1">')
                    return FakeResponse(status_code=202, text=body)
                return FakeResponse(payload=DBLP_PAYLOAD)

        src = DBLPSource()
        src._session = FakeSession()
        monkeypatch.setattr(dblp_mod.time, "sleep", lambda s: None)
        result = src._get({"q": "x", "format": "json", "h": 1})
        assert result == DBLP_PAYLOAD
        assert any("pass-challenge" in c for c in calls)

    def test_get_parses_record_xml(self, monkeypatch):
        src = DBLPSource()
        monkeypatch.setattr(src, "get", src.get)
        monkeypatch.setattr(src, "_request",
                            lambda url, params=None: FakeResponse(text=DBLP_XML))
        hit = src.get("conf/nips/YouWJCBGEWNWSCA25", "dblp")
        assert hit.title == "Spark Transformer: Reactivating Sparsity."
        assert hit.authors == ["Chong You", "Kan Wu"]
        assert hit.venue == "NeurIPS"
        assert hit.year == 2025
        assert hit.type == "conference-paper"
        assert hit.url == "https://dblp.org/rec/conf/nips/YouWJCBGEWNWSCA25.html"


# ---------------------------------------------------------------------------
# DOAJ
# ---------------------------------------------------------------------------

DOAJ_ROW = {"id": "abc123", "bibjson": {
    "title": "E2ETrADS: end-to-end transformer based autonomous driving",
    "author": [{"name": "Sotirios Spanogianopoulos"}, {"name": "Kenan Ahiska"}],
    "year": "2026", "month": "5",
    "journal": {"title": "European Transport Research Review", "publisher": "SpringerOpen",
                "issns": ["1866-8887"]},
    "abstract": "<p>Abstract</p> Adverse weather ...",
    "identifier": [{"id": "10.1186/s12544-026-00793-6", "type": "doi"},
                   {"id": "1866-8887", "type": "eissn"}],
    "link": [{"type": "fulltext", "content_type": "HTML",
              "url": "https://doi.org/10.1186/s12544-026-00793-6"}],
}}


class TestDOAJ:
    def test_parse_article(self):
        hit = DOAJSource()._parse_article(DOAJ_ROW)
        assert hit.source == "doaj"
        assert hit.id == "10.1186/s12544-026-00793-6"
        assert hit.authors == ["Sotirios Spanogianopoulos", "Kenan Ahiska"]
        assert hit.year == 2026
        assert hit.venue == "European Transport Research Review"
        assert hit.open_access is True
        assert "<p>" not in hit.abstract
        assert hit.url == "https://doi.org/10.1186/s12544-026-00793-6"

    def test_search_query_filters_and_oa(self, monkeypatch):
        seen = {}

        def fake_get(url, params=None, headers=None, timeout=None):
            seen["url"] = url
            seen["params"] = params
            return FakeResponse(payload={"total": 1, "results": [DOAJ_ROW]})

        monkeypatch.setattr(doaj_mod.requests, "get", fake_get)
        hits = DOAJSource().search("transformer", limit=5, year_from=2020, year_to=2025,
                                   sort="date", venue="Nature Communications")
        assert "transformer" in seen["url"]
        assert "bibjson.year" in seen["url"]
        assert "journal.title" in seen["url"]
        assert seen["params"]["sort"] == "created_date:desc"
        assert hits[0].open_access is True

    def test_get_by_doi_and_by_doaj_id(self, monkeypatch):
        monkeypatch.setattr(doaj_mod.requests, "get",
                            lambda url, params=None, headers=None, timeout=None:
                            FakeResponse(payload={"results": [DOAJ_ROW]}))
        hit = DOAJSource().get("10.1186/s12544-026-00793-6", "doi")
        assert hit is not None and hit.doi == "10.1186/s12544-026-00793-6"

        monkeypatch.setattr(doaj_mod.requests, "get",
                            lambda url, params=None, headers=None, timeout=None: FakeResponse(payload=DOAJ_ROW))
        hit2 = DOAJSource().get("abc123", "doaj")
        assert hit2 is not None and hit2.id == "10.1186/s12544-026-00793-6"


# ---------------------------------------------------------------------------
# DataCite
# ---------------------------------------------------------------------------

DATACITE_ROW = {"id": "10.5281/zenodo.25427513", "attributes": {
    "doi": "10.5281/zenodo.25427513",
    "titles": [{"title": "Alternative binders from aqueous alkali silicate solutions"}],
    "creators": [{"name": "Prof. Dr. Kaps, Christian"}, {"givenName": "Kai", "familyName": "Schuch"}],
    "publisher": "Zenodo", "publicationYear": 2020,
    "types": {"resourceTypeGeneral": "Dataset"},
    "url": "https://zenodo.org/doi/10.5281/zenodo.25427513",
    "descriptions": [{"descriptionType": "Abstract", "description": "<p>Investigations ...</p>"}],
    "citationCount": 4, "contentUrl": "https://zenodo.org/records/1/files/data.csv",
    "subjects": [{"subject": "chemistry"}],
}}


class TestDataCite:
    def test_parse(self):
        hit = DataCiteSource()._parse(DATACITE_ROW["attributes"])
        assert hit.source == "datacite"
        assert hit.id == "10.5281/zenodo.25427513"
        assert hit.title.startswith("Alternative binders")
        assert hit.authors == ["Prof. Dr. Kaps, Christian", "Kai Schuch"]
        assert hit.year == 2020
        assert hit.venue == "Zenodo"
        assert hit.type == "dataset"
        assert hit.citations_count == 4
        assert "<p>" not in hit.abstract
        assert hit.pdf_url is None

    def test_search_filters_year_and_venue(self, monkeypatch):
        seen = {}

        def fake_get(url, params=None, headers=None, timeout=None):
            seen["params"] = params
            return FakeResponse(payload={"data": [DATACITE_ROW]})

        monkeypatch.setattr(datacite_mod.requests, "get", fake_get)
        hits = DataCiteSource().search("binders", limit=5, year_from=2020, year_to=2020,
                                       sort="citations", venue="Zenodo")
        assert seen["params"]["published"] == 2020
        assert seen["params"]["sort"] == "citation-count:desc"
        assert len(hits) == 1
        assert DataCiteSource().search("binders", limit=5, year_from=2021) == []

    def test_get_by_doi(self, monkeypatch):
        monkeypatch.setattr(datacite_mod.requests, "get",
                            lambda url, headers=None, timeout=None:
                            FakeResponse(payload={"data": DATACITE_ROW}))
        hit = DataCiteSource().get("https://doi.org/10.5281/zenodo.25427513", "doi")
        assert hit is not None and hit.type == "dataset"
        assert DataCiteSource().get("not-a-doi", "auto") is None


# ---------------------------------------------------------------------------
# Registry, aliases, dispatch, venue
# ---------------------------------------------------------------------------

class TestRegistry:
    def test_all_new_sources_registered_keyless(self):
        for name in ("europepmc", "biorxiv", "dblp", "doaj", "datacite"):
            assert name in SOURCES
            assert SOURCES[name].requires_key is False
        listed = {row["name"]: row for row in list_sources()}
        assert set(SOURCES) <= set(listed)
        for name in ("europepmc", "biorxiv", "dblp", "doaj", "datacite"):
            assert name in listed
            assert listed[name]["requires_key"] is False
            assert listed[name]["configured"] is True
        for row in listed.values():
            assert row["coverage"] and row["rate_limit"]

    def test_status_shape(self):
        status = SOURCES["europepmc"].status()
        assert status["name"] == "europepmc"
        assert status["configured"] is True
        assert "life-science" in status["coverage"]

    @pytest.mark.parametrize("raw,expected", [
        ("europepmc", "europepmc"),
        ("Europe PMC", "europepmc"),
        ("europe-pmc", "europepmc"),
        ("epmc", "europepmc"),
        ("biorxiv", "biorxiv"),
        ("bioRxiv", "biorxiv"),
        ("medRxiv", "biorxiv"),
        ("DBLP", "dblp"),
        ("dblp", "dblp"),
        ("doaj", "doaj"),
        ("DOAJ", "doaj"),
        ("DataCite", "datacite"),
        ("data-cite", "datacite"),
    ])
    def test_source_aliases(self, raw, expected):
        assert normalize_source_name(raw) == expected

    @pytest.mark.parametrize("raw,expected", [
        ("pmcid", "pmcid"),
        ("PMC", "pmcid"),
        ("europepmc", "europepmc"),
        ("EPMC", "europepmc"),
        ("biorxiv", "biorxiv"),
        ("dblp", "dblp"),
        ("doaj", "doaj"),
        ("datacite", "datacite"),
    ])
    def test_id_type_aliases(self, raw, expected):
        assert normalize_id_type(raw) == expected

    @pytest.mark.parametrize("identifier,expected", [
        ("PMC4302049", "pmcid"),
        ("pmcid:PMC4302049", "pmcid"),
        ("PPR1387846", "europepmc"),
        ("conf/nips/YouWJCBGEWNWSCA25", "dblp"),
        ("journals/corr/abs-2210-10914", "dblp"),
        ("dblp:conf/nips/YouWJCBGEWNWSCA25", "dblp"),
    ])
    def test_guess_id_type_new_ids(self, identifier, expected):
        assert guess_id_type(identifier) == expected

    def test_get_source_new_names(self):
        assert get_source("Europe PMC") is SOURCES["europepmc"]
        assert get_source("bioRxiv") is SOURCES["biorxiv"]
        assert get_source("DBLP") is SOURCES["dblp"]
        assert get_source("DOAJ") is SOURCES["doaj"]
        assert get_source("DataCite") is SOURCES["datacite"]

    def test_get_paper_dispatches_new_id_types(self, monkeypatch):
        fake = PaperHit(source="europepmc", id="PMC4302049", title="T", url="u")
        monkeypatch.setattr(SOURCES["europepmc"], "get", lambda ident, it: fake)
        res = get_paper("PMC4302049", include_references=False,
                        include_citations=False, verify=False)
        assert res["paper"]["source"] == "europepmc"
        assert res["id_type"] == "pmcid"

    def test_get_paper_doi_falls_back_to_datacite(self, monkeypatch):
        fake_dc = PaperHit(source="datacite", id="10.5281/zenodo.1", title="Dataset",
                            doi="10.5281/zenodo.1", url="u", type="dataset")
        monkeypatch.setattr(SOURCES["crossref"], "get", lambda *a, **k: None)
        monkeypatch.setattr(SOURCES["openalex"], "_resolve_work", lambda *a, **k: None)
        monkeypatch.setattr(SOURCES["datacite"], "get", lambda *a, **k: fake_dc)
        res = get_paper("10.5281/zenodo.1", include_references=False,
                        include_citations=False, verify=False)
        assert res["paper"]["source"] == "datacite"


class TestVenueFilter:
    def test_search_all_passes_venue_to_sources(self, monkeypatch):
        seen = {}

        def capture(query, limit, year_from, year_to, sort, oa_only, venue=None):
            seen[venue] = seen.get(venue, 0) + 1
            return [PaperHit(source="dblp", id="conf/x", title="T", url="u", venue=venue or "")]

        monkeypatch.setattr(SOURCES["dblp"], "search", capture)
        res = search_all("attention", sources=["dblp"], limit=3, venue="NeurIPS")
        assert seen == {"NeurIPS": 1}
        assert res["hits"][0]["venue"] == "NeurIPS"

    def test_search_all_without_venue_keeps_legacy_call(self, monkeypatch):
        def legacy(query, limit, year_from, year_to, sort, oa_only):
            return [PaperHit(source="dblp", id="conf/x", title="T", url="u")]

        monkeypatch.setattr(SOURCES["dblp"], "search", legacy)
        res = search_all("attention", sources=["dblp"], limit=3)
        assert len(res["hits"]) == 1

    def test_openalex_venue_alias_resolution(self, monkeypatch):
        src = SOURCES["openalex"]
        seen = {}

        def fake_get(url, params):
            seen["url"] = url
            if "sources" in url:
                seen["venue_query"] = params["search"]
                return {"results": [{"id": "https://openalex.org/S4363606243"}]}
            seen["filter"] = params.get("filter")
            return {"results": []}

        monkeypatch.setattr(src, "_get", fake_get)
        src.search("attention", limit=3, venue="NeurIPS")
        assert seen["venue_query"] == "Neural Information Processing Systems"
        assert "locations.source.id:S4363606243" in seen["filter"]

    @pytest.mark.asyncio
    async def test_search_papers_accepts_venue(self, monkeypatch):
        import papers_mcp.server as server_mod
        from papers_mcp.server import search_papers

        seen = {}

        def mock_search(query, limit, year_from, year_to, sort, oa_only, venue=None):
            seen["venue"] = venue
            return [PaperHit(source="dblp", id="conf/x", title="T", url="u", venue="NeurIPS")]

        monkeypatch.setattr(server_mod, "_get_cached_or_execute", lambda name, args, fn: fn())
        monkeypatch.setattr(SOURCES["dblp"], "search", mock_search)
        result = await search_papers("attention venue-test", sources=["dblp"], venue="NeurIPS")
        assert seen["venue"] == "NeurIPS"
        assert result["hits"][0]["venue"] == "NeurIPS"
