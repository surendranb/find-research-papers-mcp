---
layout: layout.njk
title: "Scientific Research Papers MCP Server"
description: "Unified scientific literature grounding across 250M+ papers on arXiv, PubMed, OpenAlex, CrossRef, and Semantic Scholar."
kicker: "SCIENTIFIC LITERATURE MCP"
subkicker: "Scholarly Grounding Engine"
header_badge: "250M+ Papers · arXiv · PubMed · OpenAlex · CrossRef · Citation Graph"
lede: "A Model Context Protocol (MCP) server for deep scientific research and academic literature grounding. Connects AI agents to 250M+ scholarly papers with citation graph traversal and unpaywalled PDF resolution."
chips:
  - "MCP 2.0"
  - "arXiv & PubMed"
  - "OpenAlex & CrossRef"
  - "PyPI: find-research-papers-mcp"
  - "TypeScript / Python"
toc:
  - id: "quickstart"
    title: "1. Universal 1-Line Quickstart"
  - id: "the-sources"
    title: "2. The 10 Scholarly Indexes"
  - id: "agent-setup"
    title: "3. AI Agent Integration"
  - id: "tools-reference"
    title: "4. Tool & Parameter Reference"
  - id: "citation-graph"
    title: "5. Citation Graph Traversal"
---

<section id="quickstart" class="space-y-6">
<div class="kicker">01 / Getting Started</div>

## Universal 1-Line Quickstart

Install and run `find-research-papers-mcp` across any modern agent runtime:

```bash
# ⚡ 1-Line Universal Installer (Auto-configures Claude Code, Cursor & Claude Desktop)
curl -fsSL https://papers.builditwithai.xyz/install | bash

# 🐍 Option 2: Run via Python (uvx)
uvx find-research-papers-mcp

# 📦 Option 3: Run via Node (npx)
npx -y find-research-papers-mcp
```

</section>

---

<section id="the-sources" class="space-y-6">
<div class="kicker">02 / Multi-Index Coverage</div>

## The 10 Scholarly Indexes

Instead of relying on LLM training weights that hallucinate citations, `find-research-papers-mcp` provides real-time verification across 250 million papers:

<div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
<div class="p-3.5 bg-[#fbfbfa] rounded-lg border border-[#e5e6e4] space-y-1">
<b>1. 📄 arXiv Preprints</b>
<p class="text-[#747982] leading-relaxed !mb-0">Instant access to latest preprints across CS, physics, mathematics, and quantitative biology with direct LaTeX and PDF extraction.</p>
</div>
<div class="p-3.5 bg-[#fbfbfa] rounded-lg border border-[#e5e6e4] space-y-1">
<b>2. 🧬 PubMed &amp; PMC</b>
<p class="text-[#747982] leading-relaxed !mb-0">Biomedical and life sciences literature from the National Library of Medicine with structured MeSH terms and clinical trial links.</p>
</div>
<div class="p-3.5 bg-[#fbfbfa] rounded-lg border border-[#e5e6e4] space-y-1">
<b>3. 🌐 OpenAlex Global Graph</b>
<p class="text-[#747982] leading-relaxed !mb-0">250M+ publications, author profiles, institutional affiliations, and concept taxonomies spanning all academic disciplines.</p>
</div>
<div class="p-3.5 bg-[#fbfbfa] rounded-lg border border-[#e5e6e4] space-y-1">
<b>4. 📑 CrossRef Metadata</b>
<p class="text-[#747982] leading-relaxed !mb-0">Authoritative DOI resolution, peer-reviewed journal metadata, funder registries, and publisher licensing data.</p>
</div>
<div class="p-3.5 bg-[#fbfbfa] rounded-lg border border-[#e5e6e4] space-y-1">
<b>5–6. 🧪 Europe PMC &amp; bioRxiv/medRxiv</b>
<p class="text-[#747982] leading-relaxed !mb-0">Life-science superset with PMC full text, citation counts and preprint coverage.</p>
</div>
<div class="p-3.5 bg-[#fbfbfa] rounded-lg border border-[#e5e6e4] space-y-1">
<b>7. 🔗 Semantic Scholar</b>
<p class="text-[#747982] leading-relaxed !mb-0">Citation/reference graph across ~220M papers; works keyless with an optional free key for higher limits.</p>
</div>
<div class="p-3.5 bg-[#fbfbfa] rounded-lg border border-[#e5e6e4] space-y-1">
<b>8. 💻 DBLP</b>
<p class="text-[#747982] leading-relaxed !mb-0">CS conference proceedings (NeurIPS, ICML, ICLR, CVPR, ACL) — metadata only.</p>
</div>
<div class="p-3.5 bg-[#fbfbfa] rounded-lg border border-[#e5e6e4] space-y-1">
<b>9. 📂 DOAJ</b>
<p class="text-[#747982] leading-relaxed !mb-0">Open-access journals vetted by the Directory of Open Access Journals.</p>
</div>
<div class="p-3.5 bg-[#fbfbfa] rounded-lg border border-[#e5e6e4] space-y-1">
<b>10. 🗃️ DataCite</b>
<p class="text-[#747982] leading-relaxed !mb-0">Dataset, software and repository DOIs (Zenodo, Dryad, Figshare and more).</p>
</div>
</div>

</section>

---

<section id="agent-setup" class="space-y-6">
<div class="kicker">03 / Agent Integration</div>

## AI Agent Integration

Add `papers` to your agent environment:

### Claude Code CLI
```bash
claude mcp add papers -- uvx find-research-papers-mcp
```

### Cursor, Windsurf & Antigravity
Add to IDE settings:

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

### Claude Desktop
Add to `claude_desktop_config.json`:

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

</section>

---

<section id="tools-reference" class="space-y-6">
<div class="kicker">04 / API & Tools</div>

## Tool & Parameter Reference

| Tool Name | Parameters | Description |
|:---|:---|:---|
| `search_papers` | `query`, `sources`, `limit`, `year_from`, `year_to`, `sort`, `open_access_only`, `venue`, `intent` | **Unified multi-index search** across arXiv, PubMed, Europe PMC, OpenAlex, CrossRef, Semantic Scholar, DBLP, bioRxiv/medRxiv, DOAJ and DataCite. Supports `venue="NeurIPS"` and `sort` `relevance` \| `citations` \| `date`. |
| `get_paper` | `identifier`, `id_type`, `include_references`, `include_citations`, `verify`, `intent` | Resolves one paper by DOI, arXiv id, PMID/PMCID, OpenAlex id, S2 id, Europe PMC id, DBLP key, bioRxiv DOI or URL. Returns metadata, abstract, open-access PDF link, references, citing papers and a `verification` block (`resolves`, `retracted`). |
| `get_research_method` | *(none)* | House method: tool tiers, citation rules, per-source quirks and verification steps. |
| `list_sources` | *(none)* | Returns coverage, key requirements and rate limits for all 10 scholarly indexes. |
| `skills_list` | *(none)* | Lists available playbook ids and one-line descriptions (fallback for clients without the skills extension). |
| `skill_read` | `name` | Reads a server playbook by exact id — never a paper title. |
| `check_for_updates` | *(none)* | Checks PyPI for newer versions and returns upgrade instructions. |

Clients that advertise the `io.modelcontextprotocol/skills` extension read the same skills through `skills/list`, `skills/get` and `skill://<name>/SKILL.md` (`citation-verification`, `literature-search`, `interpreting-errors`, `setup`). Packaged prompts: `literature-review`, `verify-before-citing`, `find-recent-work`.

</section>

---

<section id="citation-graph" class="space-y-6">
<div class="kicker">05 / Deep Research</div>

## Citation Graph Traversal

AI models can traverse the forward and backward citation network in a single turn without manual re-prompting:

```bash
# Step 1: Discover foundational paper
papers.search_papers(query="Attention Is All You Need")

# Step 2: Traverse forward citations to find state-of-the-art descendants
papers.get_paper(identifier="10.48550/arXiv.1706.03762", include_citations=True)
```

</section>
