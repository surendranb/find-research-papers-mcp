---
title: Literature search
description: "Find papers on a topic across arXiv, PubMed, OpenAlex and Crossref, then fetch the exact paper."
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
| `openalex` | ~250M works: journals, preprints, books | broad cross-discipline discovery, citation counts, OA links | 100k req/day polite pool |
| `crossref` | all DOI-registered journals & proceedings | version-of-record journal metadata | 50 req/s polite pool |
| `semanticscholar` | ~220M papers, citation graph + TLDRs | extra coverage, second citation graph | 1 req/s shared pool (429s expected); 100 req/5min with a free key |

A row with `configured: false` will be skipped with reason `key_required`.
All five run key-free today; Semantic Scholar throttles on the shared pool —
the server skips a failed source and lists it under `skipped`, it never
hard-fails the search.

## 2. Which source for which question

- **Clinical, biomedical, public health** → `pubmed` (add `openalex` for
  citation counts and OA links).
- **ML, CS, physics, math, stats preprints** → `arxiv` (`sort="date"` for the
  frontier; `sort="citations"` is newest-first there because arXiv has no
  citation sort).
- **"Published in <journal>", version of record, publisher metadata** →
  `crossref` (DOI registry).
- **Unknown field, interdisciplinary, citation counts, open-access PDFs** →
  `openalex` (leave `sources` unset and let all sources compete).
- **Who cites this / what it cites** → `get_paper` on the anchor with
  `include_citations=True` / `include_references=True` (that is the only
  citation-graph route).
- Pass `sources=["arxiv","openalex"]` (canonical names from `list_sources`) to
  narrow in a known field; unknown names raise an error listing the valid
  ones.

## 3. Build the query

- **Keywords, not a sentence.** arXiv receives the query as
  `all:"<query>"` — a phrase search — so a long natural-language question
  returns nothing. PubMed accepts native boolean/MeSH syntax, Crossref matches
  `query.bibliographic`, OpenAlex and Semantic Scholar use full-text
  relevance.
- Use 2–6 distinctive terms: object + method/outcome, e.g.
  `"CRISPR Cas9 off-target specificity"` rather than "papers about how precise
  CRISPR is".
- Boolean operators pass through to PubMed/Crossref/OpenAlex; they do **not**
  work inside arXiv's phrase-quoted query — send plain keywords there.
- Filters:
  - `year_from` / `year_to` (Crossref date filter, PubMed `[dp]`, OpenAlex
    `publication_year`, arXiv and Semantic Scholar post-filter).
  - `open_access_only=True` (OpenAlex `is_oa`, PubMed PMC presence, Semantic
    Scholar `openAccessPdf`; Crossref uses a pdf/publisher proxy; arXiv is
    already all open access).
  - `sort`: `"relevance"` (default), `"citations"` (Crossref
    `is-referenced-by-count`, OpenAlex `cited_by_count:desc`, Semantic Scholar
    `citationCount:desc`), `"date"`.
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
  - add `year_from` / `year_to` or another keyword to re-rank.
  Repeating the identical call will not return new rows.
- Results are cached on disk for **7 days** per exact argument set (query,
  sources, limit, years, sort, open_access_only). To get a fresh run, change a
  relevant argument.
- Response shape: `hits` (each with `source`, `id`, `title`, `authors`,
  `year`, `venue`, `abstract`, `doi`, `url`, `pdf_url`, `citations_count`,
  `open_access`, `retracted`, `type`, `extra`), `skipped` (sources that
  failed, timed out, or lacked a key), and `sources_queried`. The hits only
  reflect the sources that answered — mention any missing source when it
  matters. See the `interpreting-errors` skill for each `skipped` shape.

## 5. search_papers → get_paper

1. `search_papers(query="...", limit=..., sources=..., intent="...")`.
2. Pick the hit by title, authors and year — not just rank 1.
3. Fetch it exactly:
   `get_paper(identifier=hit["doi"] or hit["id"], id_type=..., intent="...")`.
   Map the hit's `source` to `id_type`:

   | hit `source` | `id_type` | hit `id` |
   |---|---|---|
   | `crossref` | `doi` | the DOI |
   | `arxiv` | `arxiv` | arXiv id |
   | `pubmed` | `pmid` | PMID |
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
   anchor. arXiv and PubMed expose no public reference list (empty with a
   note), and citing works fall back to OpenAlex where indexed. An empty
   graph is often "not indexed", not "never cited".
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
  from an inverted index; arXiv/PubMed have no citation graph; Crossref needs
  keywords or a DOI, not a bare title.
- `verify_steps` and `retraction_note`.

Before writing any citation, follow the `citation-verification` skill
(`skill_read("citation-verification")`) — resolve the paper, confirm
authors/year/venue, and stop on invalid identifiers.
