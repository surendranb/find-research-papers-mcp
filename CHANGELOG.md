# Changelog

All notable changes to `find-research-papers-mcp` are documented here.

## [0.7.1] - 2026-12-27

### Fixed

- **Skills catalog loading** — skill markdown is now fetched concurrently (8 workers) and the assembled extension catalog is cached for 10 minutes; successful GitHub skill fetches are cached in the shared loader, cutting repeated `skills/list` latency.
- **Skills extension preference** — server instructions and the `skills_list` / `skill_read` descriptions now point at the native skills extension when the client advertises `io.modelcontextprotocol/skills`, instead of directing clients to the fallback tools.
- **Single canonical skill loader** — consolidated on `skills/<name>/SKILL.md` and removed the duplicate flat `skills/<name>.md` copies, so the extension, the `skill://` resources and `skill_read` all serve the same files. GitHub remains the primary source with bundled skills as the offline fallback.
- **Tests** — added coverage for parallel fetching, the TTL cache, the canonical loader and the instruction wording.

## [0.7.0] - 2026-12-26

### Added

- Keyless sources: Europe PMC, bioRxiv/medRxiv, DBLP, DOAJ, DataCite, plus a venue filter.
- npm wrapper published via OIDC trusted publishing.

## [0.6.0] - 2026-12-26

### Added

- `citation-verification` and `literature-search` skills.
- Clarified `skill_read` description to state it is not a paper search.
