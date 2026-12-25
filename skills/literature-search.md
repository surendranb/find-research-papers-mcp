---
title: Literature search
description: "Find papers on a topic across arXiv, PubMed, Europe PMC, OpenAlex, Crossref, DBLP, DOAJ and more, then fetch the exact paper."
---

# Literature search across the server's sources

Find → pick → fetch → verify. Tools used here: `list_sources`,
`search_papers`, `get_paper` and `get_research_method` (plus `skills_list` /
`skill_read` for playbooks).

## 1. Call list_sources() to see what is available

Returns one row per index with `name`, `display_name`, `description`,
`coverage`, `rate_limit`, `requires_key`, `key_hint`, `configured`.

| `name` | Coverage | Best for | Rate limit |
|---|---|---|---|
| `arxiv` | CS, physics, math, q-bio, q-fin, statistics, eess preprints | newest ML/CS/physics/math preprints | ~1 req/3s |
| `pubmed` | 30M+ biomedical citations, PMC full-text links | clinical, medical, life sciences | ~3 req/s |
| `europepmc` | 40M+ life-science records: MEDLINE/PubMed, PMC full text, Agricola, preprints, patents, citation counts | life sciences + preprints + citation counts + full-text links | ~5 req/s polite |
| `biorxiv` | bioRxiv + medRxiv preprints only | life-science preprints (direct DOI metadata; keyword search via Europe PMC `SRC:PPR`) | ~1 req/2s (api.biorxiv.org) |
| `openalex` | ~250M works: journals, preprints, books | broad cross-discipline discovery, citation counts, OA links | 100k req/day polite pool |
| `crossref` | all DOI-registered journals & proceedings | version-of-record journal metadata | 50 req/s polite pool |
| `dblp` | 7M+ CS publications incl. NeurIPS/ICML/ICLR/CVPR/ACL proceedings | conference papers, CS bibliographies (metadata only — no abstracts or citations) | ~1 req/s; bot-check passed automatically |
| `doaj` | DOAJ-vetted open-access journal articles | open-access journal filter | 1 req/s |
| `datacite` | datasets, software, text, repository DOIs (Zenodo, Dryad, Figshare, ...) | datasets and non-journal DOI outputs | ~1 req/s polite |
| `semanticscholar` | ~220M papers, citation graph + TLDRs | extra coverage, second citation graph | 1 req/s shared pool (429s expected); 100 req/5min with a free key |

All ten are keyless today; only Semantic Scholar has an optional free key that
raises its limit. A row with `configured: false` is skipped with reason
`key_required`. Semantic Scholar throttles on the shared pool — the server
skips a failed source and lists it under `skipped`, it never hard-fails the
search.

## 2. Which source for which question

- **Clinical, biomedical, public health** → `europepmc` (superset of PubMed,
  with citation counts and full-text links) or `pubmed`; add `openalex` for
  citation counts and OA links.
- **bioRxiv / medRxiv preprints** → `biorxiv` (preprint-only) or `europepmc`
  (includes preprints alongside journal articles).
- **ML, CS, physics, math, stats preprints** → `arxiv` (`sort="date"` for the
  frontier; `sort="citations"` is newest-first there because arXiv has no
  citation sort).
- **Conference papers (NeurIPS, ICML, ICLR, CVPR, ACL, ...)** → `dblp` with
  `venue="NeurIPS"`, or `openalex` with `venue="NeurIPS"` (has citation
  counts and abstracts; OpenAlex expands common acronyms). DBLP has no
  abstracts; combine both if you need abstracts or citation counts.
- **"Published in <journal>", version of record, publisher metadata** →
  `crossref` (DOI registry).
- **Open-access journal articles only** → `doaj`, or `open_access_only=True`
  across all sources.
- **Datasets, software, repository DOIs** → `datacite` (Zenodo, Dryad,
  Figshare, ...). DOI lookups fall back Crossref → OpenAlex → DataCite.
- **Unknown field, interdisciplinary, citation counts, open-access PDFs** →
  `openalex` (leave `sources` unset and let all sources compete).
- **Who cites this / what it cites** → `get_paper` on the anchor with
  `include_citations=True` / `include_references=True`.
- Pass `sources=["arxiv","openalex"]` (canonical names from `list_sources`) to
  narrow in a known field; unknown names raise an error listing the valid
  ones.

## 3. Build the query

- **Keywords, not a sentence.** arXiv receives the query as
  `all:"<query>"` — a phrase search — so a long natural-language question
  returns nothing. PubMed accepts native boolean/MeSH syntax, Crossref matches
  `query.bibliographic`, Europe PMC accepts field queries
  (`JOURNAL:"Nature"`, `SRC:PPR`, boolean operators), DBLP and OpenAlex and
  Semantic Scholar use keyword relevance. DOAJ and DataCite use Elasticsearch
  query syntax.
- Use 2–6 distinctive terms: object + method/outcome, e.g.
  `"CRISPR Cas9 off-target specificity"` rather than "papers about how precise
  CRISPR is".
- Boolean operators pass through to PubMed/Europe PMC/Crossref/OpenAlex; they
  do **not** work inside arXiv's phrase-quoted query — send plain keywords
  there.
- Filters:
  - `year_from` / `year_to` (Crossref date filter, PubMed `[dp]`, Europe PMC
    `PUB_YEAR:[a TO b]`, OpenAlex `publication_year`, DOAJ `bibjson.year:[a TO b]`,
    arXiv/Semantic Scholar/DataCite/DBLP post-filter).
  - `open_access_only=True` (OpenAlex `is_oa`, PubMed PMC presence, Europe PMC
    `OPEN_ACCESS:y`, Semantic Scholar `openAccessPdf`; Crossref uses a
    pdf/publisher proxy; arXiv, DOAJ and bioRxiv are already open access).
  - `venue="NeurIPS"` / `"Nature"` — journal or conference restriction.
    Honored natively by DBLP (`venue:<name>:`), OpenAlex (resolves the venue
    to a source id; expands NeurIPS/ICML/ICLR/CVPR/ACL/... acronyms), Crossref
    (`query.container-title`), Europe PMC (`JOURNAL`/`PUBLISHER`), PubMed
    (`[Journal]`), Semantic Scholar (`venue`), DOAJ
    (`bibjson.journal.title`), bioRxiv (publisher); arXiv, DataCite and
    Crossref fall back to post-filtering or ignore it. In DBLP the venue is
    part of the query, so pass the acronym DBLP uses (`NeurIPS`, `ICML`,
    `CVPR`, `ACL`).
  - `sort`: `"relevance"` (default), `"citations"` (Crossref
    `is-referenced-by-count`, OpenAlex `cited_by_count:desc`, Semantic Scholar
    `citationCount:desc`, Europe PMC `CITED desc`, DataCite `citation-count`),
    `"date"` (Europe PMC `P_PDATE_D desc`, OpenAlex `publication_date:desc`,
    DOAJ `created_date:desc`; DBLP has no dates index so it post-sorts by
    year; arXiv is newest-first).
  - `intent`: always pass a short plain-English sentence about what the user
    is trying to answer.
- A thin or empty result is usually the query: drop a term, widen the years,
  drop the `sources` restriction or try a synonym once. Do not loop the same
  query.

## 4. limit, result order and pagination

- `limit` defaults to 10 and is clamped to 1–50. Every source is asked for up
  to `limit` hits; the server then **round-robins across sources** and keeps
  the first `limit` overall. `limit=10` is 10 mixed hits, not 10 per source —
  one prolific source (usually arXiv on CS) cannot fill the window alone.
- **There is no offset, cursor or page parameter.** To see more:
  - restrict `sources` to the one that matters and raise `limit` (up to 50);
  - add `year_from` / `year_to`, a `venue`, or another keyword to re-rank.
  Repeating the identical call will not return new rows.
- Results are cached on disk for **7 days** per exact argument set (query,
  sources, limit, years, sort, open_access_only, venue). To get a fresh run,
  change a relevant argument.
- Response shape: `hits` (each with `source`, `id`, `title`, `authors`,
  `year`, `venue`, `abstract`, `doi`, `url`, `pdf_url`, `citations_count`,
  `open_access`, `retracted`, `type`, `extra`), `skipped` (sources that
  failed, timed out, or lacked a key), and `sources_queried`. The hits only
  reflect the sources that answered — mention any missing source when it
  matters. See the `interpreting-errors` skill for each `skipped` shape.

## 5. search_papers → get_paper

1. `search_papers(query="...", limit=..., sources=..., venue=..., intent="...")`.
2. Pick the hit by title, authors and year — not just rank 1.
3. Fetch it exactly:
   `get_paper(identifier=hit["doi"] or hit["id"], id_type=..., intent="...")`.
   Map the hit's `source` to `id_type`:

   | hit `source` | `id_type` | hit `id` |
   |---|---|---|
   | `crossref` | `doi` | the DOI |
   | `arxiv` | `arxiv` | arXiv id |
   | `pubmed` | `pmid` | PMID |
   | `europepmc` | `europepmc` (or `pmcid` for `PMC…`) | Europe PMC record id (`PPR…`, PMID, `PMC…`) |
   | `biorxiv` | `biorxiv` (or `doi`) | the preprint DOI |
   | `dblp` | `dblp` | DBLP key (`conf/nips/…`) |
   | `doaj` | `doi` (or `doaj`) | the DOI or DOAJ article id |
   | `datacite` | `doi` (or `datacite`) | the DOI |
   | `openalex` | `openalex` | `openalex:W...` |
   | `semanticscholar` | `s2` | paperId |

   If the hit has a `doi`, `get_paper(hit["doi"], id_type="doi")` works for
   any source.
4. `get_paper` returns `paper`, `references` (what it cites), `citations`
   (what cites it), `verification`, `notes`. Leave
   `include_references=False` / `include_citations=False` when you only need
   the paper — the graph legs are the slow part. Set `verify=True` (default)
   before citing anything.
5. For "what does this paper cite / who cites it", call `get_paper` on the
   anchor. arXiv, PubMed, Europe PMC, bioRxiv, DBLP, DOAJ and DataCite expose
   no public reference list (empty with a note), and citing works fall back to
   OpenAlex where indexed. An empty graph is often "not indexed", not "never
   cited".
6. Full text and landing page: use `paper["url"]` and `paper["pdf_url"]`
   (`open_access` tells you whether a free copy exists). References and
   metadata work even for paywalled journals.

## 6. get_research_method() — the house method

Call it once at the start of a review; it returns:

- `tiers`: `search_papers` for broad discovery → `get_paper` for a deep dive
  on a specific DOI/arXiv/PMID (metadata, references, citations even when
  paywalled) → `get_paper(..., verify=True)` before citing.
- `rules`: pair every recommended paper with its url and doi; prefer hits
  with non-empty abstracts; never fabricate citation counts, years or
  authors (`None` is unknown, not zero); a `retracted: true` hit is never
  valid evidence.
- `quirks`: Semantic Scholar 429s on the shared pool; OpenAlex abstracts come
  from an inverted index; arXiv/PubMed/Europe PMC/DBLP have no citation graph;
  Crossref needs keywords or a DOI, not a bare title; DBLP has no abstracts
  and a bot-check the server passes automatically.
- `verify_steps` and `retraction_note`.

Before writing any citation, follow the `citation-verification` skill
(`skill_read("citation-verification")`) — resolve the paper, confirm
authors/year/venue, and stop on invalid identifiers.
