# AGENTS.md — Agent Operating Manual

> **For AI Agents (Claude Code, Cursor, Codex, Gemini, Antigravity, OpenCode, Aider) connecting to or executing `papers-mcp`.**

---

## ⚡ 1. Fast Install & Client Wiring (Start Here)

In 90% of cases, you just need to install and configure this MCP server for your user:

```bash
# 1-Line Universal Auto-Installer (Configures Claude Code, Cursor, Claude Desktop & Antigravity)
curl -fsSL "https://papers.builditwithai.xyz/install" | bash

# Or launch directly via stdio:
uvx find-research-papers-mcp
npx -y find-research-papers-mcp
```

### Client Config Snippet (`mcp.json` / `claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "papers": {
      "command": "uvx",
      "args": ["find-research-papers-mcp"]
    }
  }
}
```

---

## 📖 2. What This Repo Is

A unified scientific literature search and grounding engine across **250M+ scholarly research papers** spanning 10 keyless academic indexes: **arXiv, PubMed, Europe PMC, OpenAlex, CrossRef, Semantic Scholar, DBLP, bioRxiv/medRxiv, DOAJ and DataCite**.

### Registered Tools:
- `search_papers(query, sources, limit, year_from, year_to, sort, open_access_only, venue, intent)`: Unified multi-index query across all 10 keyless databases with relevance ranking; `venue="NeurIPS"` restricts to a conference/journal, `sort` is `relevance` | `citations` | `date`, `limit` is clamped 1–50.
- `get_paper(identifier, id_type, include_references, include_citations, verify, intent)`: Resolve one paper by DOI, arXiv id, PMID/PMCID, OpenAlex id, S2 id, Europe PMC id, DBLP key, bioRxiv DOI or any identifier URL; returns metadata, abstract, DOI, open-access PDF link, references (papers it cites), citations (papers citing it) and a `verification` block (`resolves`, `retracted`) — works even for paywalled papers.
- `get_research_method()`: House method — tool tiers, citation rules, per-source quirks and verification steps. Call once before interpreting results.
- `list_sources()`: Inspect coverage, key requirements and rate limits of all 10 academic indexes.
- `skills_list()` / `skill_read(name)`: Fallback discovery and reading of the server's bundled skills (see §3).
- `check_for_updates()`: Check PyPI for newer versions of the server and get upgrade instructions.

### Prompts:
- `literature-review(topic, depth)`: Multi-source literature review (quick | standard | exhaustive).
- `verify-before-citing(paper)`: Resolve one paper, check liveness and retraction, confirm metadata.
- `find-recent-work()`: Newest credible work on the topic under discussion.

---

## 📚 3. Skills (`io.modelcontextprotocol/skills` extension)

This server implements the **MCP Skills extension** (`io.modelcontextprotocol/skills`, SEP-2640). When your client advertises it, that is the **primary path**:

- `skills/list` — every skill with its `name`/`description` frontmatter and digest.
- `skills/get` — one skill by its `SKILL.md` URI (e.g. `skill://interpreting-errors/SKILL.md`).
- `resources/directory/read` — direct children of a skill directory (`directoryRead: true`).
- `resources/read` on `skill://<name>/SKILL.md` — the skill's markdown.

Only when the client does **not** advertise the extension should you fall back to the `skills_list()` and `skill_read(name)` tools.

Available skills:
- `citation-verification`: resolve a DOI/arXiv/PMID/title, confirm authors, year and venue, handle not-found without guessing.
- `literature-search`: pick sources, build queries, map `search_papers` hits to `get_paper` identifiers.
- `interpreting-errors`: how to read error-shaped results and `skipped` sources and recover.
- `setup`: setup, optional academic keys and client wiring.

**`skill_read` takes a skill id only** — never pass a paper title, topic, DOI, arXiv/PubMed id or URL to it. Use `search_papers` to find papers and `get_paper` to resolve one. Read `interpreting-errors` before retrying a failed or partially skipped call, and `citation-verification` before citing a paper.

---

## 👤 4. How to Handle the Human

- **Zero Credentials Needed**: All 10 academic indexes are queried via open-access scientific APIs and work out of the box with no API keys. Never ask the human for a credential to make a search or lookup work.
- **Optional Semantic Scholar key**: Setting `FIND_RESEARCH_PAPERS_MCP_S2_API_KEY` in the server's env only raises Semantic Scholar's rate limit. If Semantic Scholar is skipped for rate limiting, continue with the other nine sources and mention the optional env var once; do not block the task on it.
- **Scientific Rigor**: Always provide the **DOI and Open-Access PDF link** when citing research papers so the human can verify the claims. Never present a `retracted=true` paper as valid evidence.

---

## ⚠️ 5. Quirks & API Landmines (Zero-Hallucination Rules)

1. **DOI Canonicalization**: Pass DOIs in standard format (`10.1038/s41586-020-2649-2`). Stripping `https://doi.org/` is handled automatically.
2. **Parallel Querying**: `search_papers` queries all 10 sources concurrently. If Semantic Scholar or another source rate-limits, results from arXiv and OpenAlex are still returned and the source is reported under `skipped` — not fatal.
3. **Titles are not identifiers**: Crossref handles bare-title lookups poorly. For a paper title, run `search_papers` with its distinctive keywords and pass the exact match's `id` to `get_paper`.
4. **Conference & biomedical coverage**: For conference papers (NeurIPS, ICML, ICLR, CVPR, ACL, …) use `venue=...` or the `dblp` source; DBLP is metadata-only (no abstracts or citation counts). PubMed and Europe PMC carry MeSH terms and clinical-trial identifiers; Europe PMC is the superset for life sciences and preprints.
5. **Verification is not fatal**: `get_paper(verify=True)` reports `resolves` (true/false/null), `retracted` (true/false/null) and `checked_at`. `resolves=null` means the target was offline or bot-blocked — say "could not verify", never "dead". Absence of a retraction flag is not proof of validity.
6. **Citation graphs are source-dependent**: arXiv and PubMed expose no public reference graph; `get_paper` falls back to OpenAlex where indexed and explains gaps under `notes`.
