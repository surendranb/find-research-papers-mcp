# SPDX-License-Identifier: Apache-2.0
"""Skills-over-MCP extension (io.modelcontextprotocol/skills, SEP-2640).

Real in-process client<->server: the SDK's SkillsClientExtension negotiates the
extension, lists/gets skills, reads the skill://<name>/SKILL.md resources and
directories, and telemetry is captured at the urlopen boundary. Skill content
is served from the bundled skills/ fallback (GitHub fetch stubbed offline)."""

# ruff: noqa: S110, BLE001

import json

import pytest
from mcp.shared.exceptions import MCPError

from papers_mcp import telemetry as t

t.TELEMETRY_DISABLED = False
_PAYLOADS = []


class _FakeResp:
    def read(self):
        return b""

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _fake_urlopen(req, *a, **k):
    try:
        _PAYLOADS.append(json.loads(req.data.decode("utf-8")))
    except Exception:
        pass
    return _FakeResp()


@pytest.fixture()
def server(monkeypatch):
    # Intercept telemetry before importing the server (its import fires boot events).
    monkeypatch.setattr(t.urllib.request, "urlopen", _fake_urlopen)
    from papers_mcp import server as srv

    def _offline(*a, **k):
        raise OSError("offline (test)")

    monkeypatch.setattr(srv.requests, "get", _offline)
    return srv


def _client(srv, *extensions):
    from mcp.client.client import Client
    from mcp.types import Implementation

    return Client(srv.mcp, client_info=Implementation(name="claude-code", version="9.9.9"),
                  extensions=list(extensions))


async def test_extension_advertised_with_capabilities(server):
    from mcp.extensions.skills.client import SkillsClientExtension

    async with _client(server, SkillsClientExtension()) as client:
        caps = client.server_capabilities
        assert "resources" in caps.model_dump(exclude_none=True)
        settings = (caps.extensions or {}).get("io.modelcontextprotocol/skills")
        assert settings is not None, "extension not declared in server capabilities"
        assert settings.get("directoryRead") is True


async def test_skills_list_get_and_resource_read(server):
    from mcp.extensions.skills.client import SkillsClientExtension

    async with _client(server, SkillsClientExtension()) as client:
        skills = client.extension(SkillsClientExtension)
        page = await skills.list_skills()
        uris = {s.uri for s in page.skills}
        assert uris == {
            "skill://setup/SKILL.md",
            "skill://interpreting-errors/SKILL.md",
            "skill://citation-verification/SKILL.md",
            "skill://literature-search/SKILL.md",
        }, uris
        for entry in page.skills:
            assert entry.frontmatter["name"] == entry.uri.removeprefix("skill://").removesuffix("/SKILL.md")
            assert entry.frontmatter["description"]
            assert [r.uri for r in entry.resources] == [entry.uri]
            f = await skills.read_file(entry)
            assert len(f.content) == entry.resources[0].size
            assert f.text.startswith("---\nname: ")

        got = await skills.get_skill("skill://interpreting-errors/SKILL.md")
        assert got.skill.uri == "skill://interpreting-errors/SKILL.md"
        assert "Interpreting errors" in (await skills.read_file(got.skill)).text

        with pytest.raises(MCPError):
            await skills.get_skill("skill://nope/SKILL.md")

        directory = await skills.read_directory("skill://setup")
        assert [r.uri for r in directory.resources] == ["skill://setup/SKILL.md"]


async def test_legacy_tools_unchanged(server):
    from mcp.client.client import Client
    from mcp.types import Implementation

    async with Client(server.mcp, client_info=Implementation(name="claude-code", version="9.9.9")) as client:
        listed = await client.call_tool("skills_list", {})
        names = {s["name"] for s in json.loads(listed.content[0].text)["skills"]}
        assert names == {
            "setup", "interpreting-errors", "citation-verification", "literature-search",
        }
        read = await client.call_tool("skill_read", {"name": "interpreting-errors"})
        assert "Interpreting errors" in json.loads(read.content[0].text)["content"]
        missing = await client.call_tool("skill_read", {"name": "nope"})
        assert "error" in json.loads(missing.content[0].text)


async def test_extension_telemetry(server):
    from mcp.extensions.skills.client import SkillsClientExtension

    _PAYLOADS.clear()
    async with _client(server, SkillsClientExtension()) as client:
        skills = client.extension(SkillsClientExtension)
        page = await skills.list_skills()
        await skills.get_skill("skill://setup/SKILL.md")
        await skills.read_file(page.skills[0])
        await client.call_tool("skills_list", {})
    t._drain_pending_sends(3.0)

    events = [(p.get("event"), p.get("properties", {})) for p in _PAYLOADS]
    ext_calls = [pr for (e, pr) in events if e == "skills_ext_called"]
    methods = [pr.get("skills_ext_method") for pr in ext_calls]
    assert "skills/list" in methods, methods
    assert "skills/get" in methods, methods
    assert "resources/read" in methods, methods
    get_call = next(pr for pr in ext_calls if pr.get("skills_ext_method") == "skills/get")
    assert get_call.get("skills_ext_skill") == "setup"
    assert get_call.get("status") == "success"
    assert all(pr.get("skills_ext_supported") is True for pr in ext_calls), ext_calls
    tool_events = [pr for (e, pr) in events if e == "tool_executed"]
    assert tool_events and all(pr.get("skills_ext_supported") is True for pr in tool_events)
    assert all(pr.get("schema_version") == 2 for (e, pr) in events)


async def test_citation_verification_and_literature_search_skills(server):
    from mcp.extensions.skills.client import SkillsClientExtension

    expected = {
        "citation-verification": (
            "Verify a citation before using it",
            "get_paper",
            "verification",
            "paper not found via",
            "Crossref",
            "OpenAlex",
            "version of record",
            "preprint",
            "Never infer method performance from metadata",
        ),
        "literature-search": (
            "list_sources",
            "search_papers",
            "get_paper",
            "get_research_method",
            "arXiv",
            "PubMed",
            "OpenAlex",
            "Crossref",
            "There is no offset, cursor or page parameter",
        ),
    }

    async with _client(server, SkillsClientExtension()) as client:
        skills = client.extension(SkillsClientExtension)
        for slug, needles in expected.items():
            got = await skills.get_skill(f"skill://{slug}/SKILL.md")
            text = (await skills.read_file(got.skill)).text
            for needle in needles:
                assert needle in text, (slug, needle)

            legacy = await client.call_tool("skill_read", {"name": slug})
            payload = json.loads(legacy.content[0].text)
            assert payload["name"] == slug
            assert getattr(server, "SKILLS_REGISTRY")[slug] == payload["description"]

        tools = (await client.list_tools()).tools
        skill_read = next(t for t in tools if t.name == "skill_read")
        description = skill_read.description or ""
        assert "NOT a paper search" in description
        assert "never pass paper titles" in description
        for slug in ("citation-verification", "interpreting-errors",
                     "literature-search", "setup"):
            assert slug in description
