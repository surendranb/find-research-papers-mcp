---
title: Citation verification
description: "Verify a citation before using it: resolve DOI/arXiv/PMID/title, confirm authors, year and venue, and handle not-found without guessing."
---

# Verify a citation before using it

Workflow for checking a bibliographic claim against this server before it goes
into a draft, bibliography, or answer. Tools used here: `search_papers`,
`get_paper`, `get_research_method` and `list_sources` (plus `skills_list` /
`skill_read` for playbooks).

## 1. Pick an identifier — a title is not one

`get_paper(identifier, id_type="auto")` resolves exactly one paper. Strongest
identifier first:

| What you have | `id_type` | Owning index | Examples |
|---|---|---|---|
| DOI | `doi` | Crossref (OpenAlex, then DataCite fallback) | `10.1038/s41586-020-2649-2`, `https://doi.org/10.1038/...`, `doi:10.1038/...` |
| arXiv id | `arxiv` | arXiv | `2401.12345`, `2401.12345v2`, `hep-th/9901001`, `https://arxiv.org/abs/2401.12345`, DOI `10.48550/arXiv.2401.12345` |
| PMID | `pmid` | PubMed | bare 7–9 digit number, `PMID: 12345678`, `https://pubmed.ncbi.nlm.nih.gov/12345678/` |
| OpenAlex work id | `openalex` | OpenAlex | `W2741809807`, `openalex:W2741809807`, `https://openalex.org/works/W...` |
| Semantic Scholar id | `s2` | Semantic Scholar | 40-char hex UUID or the semanticscholar.org/paper/... URL |
| PMCID | `pmcid` | Europe PMC | `PMC4302049`, `pmcid:PMC4302049` |
| Europe PMC id | `europepmc` | Europe PMC | preprint id `PPR1387846`, `europepmc:PPR1387846` |
| bioRxiv / medRxiv DOI | `biorxiv` | bioRxiv / medRxiv API | `10.1101/2020.03.17.995670`, `10.64898/...` |
| DBLP key | `dblp` | DBLP | `conf/nips/YouWJCBGEWNWSCA25`, `dblp:conf/nips/...`, `https://dblp.org/rec/...` |
| DOAJ article id | `doaj` | DOAJ | DOAJ article id (or search by DOI) |
| DataCite DOI | `datacite` | DataCite | dataset/software DOIs (`10.5281/zenodo...`); also reached by the `doi` fallback |

- `id_type="auto"` guesses from the identifier's shape: arXiv URL/id/DOI →
  arxiv; `doi.org` / `doi:` / `10.xxxx/` → doi; `W…` / OpenAlex URL →
  openalex; S2 URL/UUID → s2; `dblp:` / `conf/…` / `journals/…` → dblp;
  `PMC…` → pmcid; `PPR…` → europepmc; `PMID:`/PubMed URL or a 7–9 digit number
  → pmid; anything else falls back to `doi`.
- An arXiv DOI (`10.48550/arXiv.*`) is re-routed to arXiv and is **not**
  passed to Crossref or OpenAlex.
- If the guess is wrong the result is a not-found error; retry **once** with
  the explicit `id_type` (the error text says this).
- **Never pass a paper title to `get_paper`** (or to `skill_read`) — it is not
  an identifier and Crossref cannot resolve a bare title. With a title only:
  call `search_papers(query="<distinctive title words>", intent="verify citation")`,
  match the hit on title (and year/authors if ambiguous), then
  `get_paper(hit["doi"] or hit["id"], id_type=<see below>)`.
- Mapping a search hit to `get_paper`: `crossref` → `doi` (its `id` is the
  DOI), `arxiv` → `arxiv`, `pubmed` → `pmid`, `europepmc` → `europepmc` (or
  `pmcid` for `PMC…` ids), `biorxiv` → `biorxiv`, `dblp` → `dblp`,
  `doaj` → `doi`, `datacite` → `doi`, `openalex` → `openalex` (its `id` is
  `openalex:W…`), `semanticscholar` → `s2` (its `id` is the paperId).
  When the hit carries a `doi`, `get_paper(doi, id_type="doi")` works
  regardless of which source returned it.

## 2. Call get_paper with verification on

```
get_paper(identifier=..., id_type=..., include_references=False,
          include_citations=False, verify=True,
          intent="verify citation before adding it to ...")
```

- `verify=True` is the default and adds the `verification` block. Keep it on.
- Turn `include_references` / `include_citations` off when you only need the
  metadata — the graph legs are the slow part and not needed to check a
  citation. Leave them on when the user also wants what the paper cites/was
  cited by.
- A successful result has `paper`, `id_type` (the type actually used),
  `notes`, and `verification`; `references` / `citations` when requested.

`paper` fields: `source`, `id`, `title`, `authors`, `year`, `venue`,
`abstract`, `doi`, `url`, `pdf_url`, `citations_count`, `open_access`,
`retracted`, `type`, `extra`. Guaranteed non-empty are `source`, `id`,
`title`, `url`; everything else is best-effort and may be `null`/empty.

## 3. Confirm authors, year and venue from the record

Compare the draft citation field by field against `paper`, and report every
mismatch instead of silently rewriting the user's citation:

- **Authors** — use `paper.authors` (full names as the index returned them).
  Do not add, drop, reorder, or invent initials. A missing or extra author is a
  mismatch to flag.
- **Year** — `paper.year`. `null` means the index did not supply it: say
  "year unknown" or check the landing page; never guess the year from the
  DOI or the citation itself.
- **Venue** — `paper.venue` (Crossref `container-title`; OpenAlex primary
  location source display name; Europe PMC journal; DBLP `booktitle`/`journal`;
  DOAJ journal; DataCite container/publisher; PubMed journal; arXiv records
  say `arXiv`). A preprint venue is not a journal.
- **Title** — `paper.title`; publisher deposits can differ in casing/symbols
  from the preprint title.
- **DOI and URL** — copy `paper.doi` and `paper.url` verbatim; always present
  both when citing.
- **Type** — `preprint` for arXiv; Crossref work types (`journal-article`,
  `proceedings-article`, …); OpenAlex work types (`article`, `preprint`,
  `book-chapter`, `review`, …); PubMed `journal-article`; Semantic Scholar
  `paper`.

## 4. Version of record vs preprint

The same study often exists twice: as a preprint (arXiv, `type: "preprint"`,
`venue: "arXiv"`, `source: "arxiv"`) and as the published article (a journal
DOI registered with Crossref).

- Cite the **version of record** when one exists. To find it, call
  `search_papers` with the title keywords (`sources=["crossref","openalex"]`
  helps) and look for the journal hit with the same title/authors; or resolve
  the arXiv id with `get_paper` and inspect `paper.doi` — arXiv records carry
  the publisher DOI there when published. The `10.48550/arXiv.*` DOI is the
  preprint's own identifier, not a journal DOI.
- If only the preprint exists, cite it as a preprint: include the arXiv id
  (with the version suffix if you were given one), `venue: arXiv`, and the
  date. Never describe a preprint as "published in <journal>".
- OpenAlex aggregates both records and its citation counts merge them; decide
  by `type`/`source` and `doi`, not by venue alone.
- If the user's journal citation resolves to a preprint or a different work,
  report the mismatch — do not swap the DOI silently.

## 5. Crossref vs OpenAlex metadata

- **DOI lookups go to Crossref first.** OpenAlex is consulted only when
  Crossref has no record for the DOI (DataCite, CNKI, institutional DOIs).
- **Crossref** is the publisher-deposited record: title, authors, container
  title, issued year, type, `is-referenced-by-count`, abstract when deposited.
  It is the best source for version-of-record details, but abstracts are often
  absent.
- **OpenAlex** is an aggregated index (~250M works, preprints and books
  included): adds the `is_retracted` flag, open-access URL (`pdf_url`),
  `cited_by_count`, and an abstract reconstructed from an inverted index
  (short or odd-spaced text is OpenAlex's doing, not a server bug).
- **PubMed** carries the MEDLINE journal name, PMID, and a PMC link when free
  full text exists.
- If two sources disagree on year, venue, author spelling, or citation count,
  state which record you used and where the difference is. Citation counts
  are per-index — compare like with like.

## 6. Read the verification block before calling it verified

`verification: {resolves, retracted, checked_at}`

- `resolves: true` — the landing page (DOI, arXiv abs or PubMed URL) answered;
  the identifier is live.
- `resolves: false` — HTTP 404/410: the identifier is likely dead or wrong.
  Do not cite it; search for the title instead.
- `resolves: null` — the landing page did not answer (offline, timeout or
  bot-blocked; `verification.error` explains). Say "could not verify" — never
  "this paper does not exist".
- `retracted: true` — flagged retracted. Never present it as valid evidence.
  The result also carries a `RELAY TO THE USER` text block — pass it on
  verbatim. If the finding matters, search for replication or follow-up work.
- `retracted: false` — not flagged (OpenAlex's `is_retracted`).
- `retracted: null` — unknown or not indexed. Absence of a flag is **not**
  proof of validity: retraction flags lag real-world retractions.

## 7. Never infer method performance from metadata

Title, abstract, venue, year, citation count and open-access status are
bibliographic metadata. They never tell you:

- whether a method beat its baselines, effect sizes, benchmark numbers,
  p-values, sample sizes, or whether a claim replicated;
- what the paper concluded beyond the abstract — the abstract is the authors'
  summary, not the results table.

If the user asks "does this paper show X?", say metadata and the abstract
cannot confirm it, quote the abstract only if it states X, and point to
`pdf_url` / `url` for the full text. Never write "the paper shows a 20%
improvement" unless the abstract says so verbatim.

## 8. Stop on invalid identifiers — do not guess

Error shapes from `get_paper`:

- `{"error": "unknown id_type '...'"}` — use one of `auto`, `doi`, `arxiv`,
  `pmid`, `openalex`, `s2`.
- `{"error": "paper not found via <Source> (id_type=..., identifier=...)"}` —
  the owning index has no record of that identifier. The message carries its
  own numbered steps. Do each at most once:
  1. check the identifier for typos or missing characters;
  2. if `id_type` was `"auto"`, retry once with the correct explicit type;
  3. otherwise `search_papers` with the title keywords and use the matching
     hit's `doi` / `id`.

Then stop. Never loop retries on the same identifier, and never fabricate,
"repair" or guess a DOI, PMID, arXiv id, author list or year to make a
citation look valid. If it still cannot be resolved, report plainly:
"could not verify — <identifier> was not found in <source>" and ask the user
for the source or a copy of the reference.

Notes like `references unavailable: ...`, `<Source> does not expose a public
reference list`, or `citing works not available from this source` do not
invalidate the paper. Read the `interpreting-errors` skill (`skill_read`) when
a result is error-shaped or carries unexpected notes.

## Checklist before you cite

- `get_paper` returned a `paper` object, not an `error`.
- Authors, year and venue match the record (mismatches reported).
- Version of record vs preprint decided and stated.
- `verification.resolves` is `true`; `retracted` is not `true` (`null` → say
  "could not verify").
- DOI and URL copied verbatim from the record.
- No performance claim made from metadata alone.
