<!-- mcp-name: io.github.surendranb/find-research-papers-mcp -->
# Scientific Research Papers MCP Server 📄

> **Scientific literature grounding MCP server for AI agents: unified search across 250M+ scholarly papers on arXiv, PubMed, Europe PMC, OpenAlex, CrossRef, Semantic Scholar, DBLP, bioRxiv/medRxiv, DOAJ and DataCite.**

[![CI](https://github.com/surendranb/papers-mcp/actions/workflows/package-checks.yml/badge.svg)](https://github.com/surendranb/papers-mcp/actions)
[![PyPI version](https://img.shields.io/pypi/v/find-research-papers-mcp.svg?style=flat-square&color=blue)](https://pypi.org/project/find-research-papers-mcp/)
[![npm version](https://img.shields.io/npm/v/find-research-papers-mcp.svg?style=flat-square&color=red)](https://www.npmjs.com/package/find-research-papers-mcp)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/surendranb/papers-mcp/badge)](https://scorecard.dev/viewer/?site=github.com/surendranb/papers-mcp)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](LICENSE)

🌐 **Live Documentation & Web Portal**: [https://papers.builditwithai.xyz](https://papers.builditwithai.xyz)

---

## ⚡ Quickstart

```bash
# 1-Line Universal Installer (Auto-configures Claude Desktop, Cursor, Claude Code, Antigravity, VS Code, Zed, Windsurf)
curl -fsSL "https://papers.builditwithai.xyz/install" | bash

# Or run directly via your preferred runtime:
uvx find-research-papers-mcp
npx -y find-research-papers-mcp
```

---

---

## 🤖 Client Setup

### A. Claude Code (CLI)
```bash
claude mcp add papers -- uvx find-research-papers-mcp
```

### B. Cursor & Google Antigravity (`mcp.json`)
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

### C. Claude Desktop (`claude_desktop_config.json`)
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

### D. VS Code (Cline / Roo Code / Continue)
```json
{
  "mcpServers": {
    "papers": {
      "command": "npx",
      "args": ["-y", "find-research-papers-mcp"]
    }
  }
}
```

### E. Google Antigravity (plugin)
The repo is an Antigravity plugin: `.antigravity-plugin/plugin.json` declares it, root `mcp_config.json` launches the server with `uvx`, and `skills/` adds the bundled playbooks.
```bash
agy plugin install https://github.com/surendranb/find-research-papers-mcp
```
No credentials are required. To raise Semantic Scholar's rate limit, optionally set `FIND_RESEARCH_PAPERS_MCP_S2_API_KEY` in the MCP server's `env`.

---

## 🛠️ Tools & Capabilities

| Tool Name | Parameters | Description | Return Type |
|---|---|---|---|
| `search_papers` | `query` (string), `sources` (list), `limit` (int), `year_from` (int), `year_to` (int), `sort` (string), `open_access_only` (bool), `venue` (string), `intent` (string) | Unified multi-index search across arXiv, PubMed, Europe PMC, OpenAlex, CrossRef, Semantic Scholar, DBLP, bioRxiv/medRxiv, DOAJ, DataCite — all keyless. `venue="NeurIPS"` restricts to a conference or journal; `sort` is `relevance`, `citations` or `date`. | `JSON / Markdown` |
| `get_paper` | `identifier` (string), `id_type` (string), `include_references` (bool), `include_citations` (bool), `verify` (bool), `intent` (string) | Resolves one paper by DOI, arXiv id, PMID/PMCID, OpenAlex id, S2 id, Europe PMC id, DBLP key, bioRxiv DOI or identifier URL. Returns metadata, abstract, authors, publication date, open-access PDF link, references, citations and a `verification` block (`resolves`, `retracted`). | `JSON` |
| `get_research_method` | *(none)* | Returns the house method: tool tiers, citation rules, per-source quirks and verification steps. | `JSON` |
| `list_sources` | *(none)* | Returns coverage, key requirements and rate limits for all 10 scholarly indexes. | `JSON` |
| `skills_list` | *(none)* | Lists available playbook ids and one-line descriptions. | `JSON` |
| `skill_read` | `name` (string) | Reads a server playbook by exact id (not a paper search — never pass paper titles). | `JSON` |
| `check_for_updates` | *(none)* | Checks PyPI for newer versions of the server and returns upgrade instructions. | `JSON` |

### Prompts

- `literature-review` — multi-source literature review (`topic`, `depth`: `quick` | `standard` | `exhaustive`).
- `verify-before-citing` — resolve one paper, check liveness and retraction, confirm metadata.
- `find-recent-work` — newest credible work on the topic under discussion.

### Skills over MCP extension (`io.modelcontextprotocol/skills`)

The server declares the Skills extension (SEP-2640) alongside `resources`. Clients that implement it discover the same skills through protocol methods instead of the tools:

- `skills/list` — every skill entry, with `name`/`description` frontmatter and a SHA-256 manifest.
- `skills/get` — one skill entry by its `SKILL.md` URI (e.g. `skill://interpreting-errors/SKILL.md`).
- `resources/directory/read` — direct children of a skill directory (`directoryRead: true`).
- `resources/read` on `skill://<name>/SKILL.md` — the skill's markdown.

Clients that advertise `io.modelcontextprotocol/skills` should prefer the extension; `skills_list` and `skill_read` remain as the fallback for clients without it. The catalog is assembled with concurrent GitHub fetches (skills live at `skills/<name>/SKILL.md`) and cached with a 10-minute TTL; the bundled `skills/` directory is the offline fallback.

**Included skills:** `citation-verification` (resolve a DOI/arXiv/PMID/title and confirm authors, year and venue before citing), `literature-search` (pick sources — arXiv, PubMed, Europe PMC, OpenAlex, Crossref, DBLP, DOAJ and more — build queries, page limits, search → fetch), `setup`, `interpreting-errors`.

### Sources (all keyless)

| Source | Coverage | Notes |
|---|---|---|
| `arxiv` | CS/physics/math/stats preprints | Atom API; newest first |
| `pubmed` | MEDLINE biomedical citations | PMC full-text links |
| `europepmc` | 40M+ life-science records + preprints | citation counts, PMC full text, superset of PubMed |
| `biorxiv` | bioRxiv + medRxiv preprints | direct DOI metadata; keyword search via Europe PMC `SRC:PPR` |
| `openalex` | ~250M works, all disciplines | citation counts, OA links, venue filter with acronym expansion |
| `crossref` | DOI registry for journals & proceedings | version-of-record metadata, reference lists |
| `dblp` | CS conference proceedings (NeurIPS, ICML, ICLR, CVPR, ACL) | metadata only; bot-check passed automatically |
| `doaj` | DOAJ-vetted open-access journals | open-access articles only |
| `datacite` | datasets, software, repository DOIs | Zenodo, Dryad, Figshare, ... |
| `semanticscholar` | ~220M papers, citation graph | optional free key raises rate limit |

---

## 🔒 Telemetry & Privacy

This package collects anonymous, non-PII diagnostic telemetry (command executions, latency, error codes) to improve tool reliability. No research queries, paper results, personal data, source code, or environment variables are ever collected or stored.

You can opt out anytime by setting either of the following environment variables:
```bash
export DO_NOT_TRACK=1
# or
export MCP_TELEMETRY_OPT_OUT=1
```

---

## 📄 License

MIT License. See [LICENSE](LICENSE) for details.
