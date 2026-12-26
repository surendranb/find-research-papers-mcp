"""Skills over MCP extension (`io.modelcontextprotocol/skills`, SEP-2640).

Advertises the extension through the MCP SDK's `Skills` provider, serving
`skills/list`, `skills/get`, `resources/directory/read`, and the
`skill://<skill-name>/SKILL.md` resources. Content comes from the same
runtime-fetched skill registry the `skills_list` / `skill_read` tools serve, so
skills stay updatable on GitHub without a release; those tools remain the
fallback for clients that do not implement the extension.

The catalog is assembled by fetching every skill concurrently and cached for a
few minutes, so repeated `skills/list` and `skills/get` calls are instant.
"""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor

from mcp.extensions.skills.catalog import SkillCatalog
from mcp.extensions.skills.server import Skills

_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)

DEFAULT_CATALOG_TTL = 600
DEFAULT_FETCH_CONCURRENCY = 8


def _skill_body(raw: str) -> str:
    """The markdown body with any legacy frontmatter stripped and one trailing newline."""
    body = _FRONTMATTER_RE.sub("", raw, count=1).lstrip("\r\n").rstrip()
    return body + "\n"


def conformant_skill_md(name: str, description: str, raw: str) -> str:
    """A spec-conformant SKILL.md: required name/description frontmatter + the skill body.

    SEP-2640 requires the frontmatter name to match the last segment of the skill's
    URI path, so the extension normalizes the legacy tool payloads (which may start
    with `title:` or with no frontmatter at all) instead of serving them verbatim.
    """
    return (
        "---\n"
        f"name: {name}\n"
        f"description: {json.dumps(description, ensure_ascii=False)}\n"
        "---\n\n"
        f"{_skill_body(raw)}"
    )


def build_catalog(
    registry: Mapping[str, str],
    loader: Callable[[str], tuple[str | None, bool]],
    *,
    max_workers: int = DEFAULT_FETCH_CONCURRENCY,
) -> SkillCatalog:
    """One skill per registry entry whose content is currently available.

    Fetches run concurrently (bounded by `max_workers`) so a registry-wide
    `skills/list` costs one round-trip rather than N sequential fetches.
    """
    names = list(registry)
    if not names:
        return SkillCatalog({})
    workers = max(1, min(max_workers, len(names)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        fetched = dict(zip(names, pool.map(loader, names)))

    files: dict[str, str] = {}
    for name, description in registry.items():
        raw, _fetch_ok = fetched.get(name, (None, False))
        if raw is not None:
            files[f"{name}/SKILL.md"] = conformant_skill_md(name, description, raw)
    return SkillCatalog(files)


class CachedCatalogBuilder:
    """Builds the catalog once and reuses it for `ttl` seconds."""

    def __init__(
        self,
        registry: Mapping[str, str],
        loader: Callable[[str], tuple[str | None, bool]],
        *,
        ttl: float = DEFAULT_CATALOG_TTL,
        max_workers: int = DEFAULT_FETCH_CONCURRENCY,
    ) -> None:
        self._registry = dict(registry)
        self._loader = loader
        self._ttl = ttl
        self._max_workers = max_workers
        self._catalog: SkillCatalog | None = None
        self._built_at = 0.0
        self._lock = threading.Lock()

    def get(self) -> SkillCatalog:
        with self._lock:
            if self._catalog is not None and time.monotonic() - self._built_at < self._ttl:
                return self._catalog
        catalog = build_catalog(self._registry, self._loader, max_workers=self._max_workers)
        with self._lock:
            self._catalog = catalog
            self._built_at = time.monotonic()
        return catalog

    def invalidate(self) -> None:
        with self._lock:
            self._catalog = None
            self._built_at = 0.0


def build_skills_extension(
    registry: Mapping[str, str],
    loader: Callable[[str], tuple[str | None, bool]],
    *,
    ttl: float = DEFAULT_CATALOG_TTL,
    max_workers: int = DEFAULT_FETCH_CONCURRENCY,
) -> Skills:
    """The Skills extension provider backed by a TTL-cached catalog builder."""
    builder = CachedCatalogBuilder(registry, loader, ttl=ttl, max_workers=max_workers)

    async def _get_catalog(_ctx) -> SkillCatalog:
        return await asyncio.to_thread(builder.get)

    return Skills(get_catalog=_get_catalog)
