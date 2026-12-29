import asyncio
import json

import pytest
from starlette.testclient import TestClient

from startaste.db import database, init_database
from startaste.mcp.auth import hash_token
from startaste.mcp.server import build_app, build_mcp, transport_security
from startaste.sources.github.models import GithubStar
from startaste.sources.hn.models import HnStory

TOOLS = {
    "search_stars",
    "search_upvotes",
    "get_item",
    "overview",
    "top_topics",
    "top_languages",
    "top_domains",
}


@pytest.fixture
def tokens_file(tmp_path):
    path = tmp_path / "tokens.json"
    path.write_text(json.dumps([{"name": "pim", "hash": hash_token("good-token")}]))
    return path


def _call(tool, **arguments):
    """Call a tool the way a client does and return the parsed payload."""
    result = asyncio.run(build_mcp().call_tool(tool, arguments))
    assert not result.is_error, result.content
    assert len(result.content) == 1 and result.content[0].type == "text"
    return json.loads(result.content[0].text)


class TestEndpoints:
    def test_healthz_needs_no_credentials(self, tokens_file):
        with TestClient(build_app(tokens_file)) as client:
            response = client.get("/healthz")
        assert response.status_code == 200
        # Liveness only: nothing about the collection.
        assert response.json() == {"status": "ok"}

    def test_mcp_without_a_token_is_rejected(self, tokens_file):
        with TestClient(build_app(tokens_file)) as client:
            response = client.post("/mcp", json={})
        assert response.status_code == 401

    def test_rejection_carries_no_authentication_challenge(self, tokens_file):
        # A bare `Bearer` challenge names no realm and points at no metadata, so
        # it tells a client nothing — while sending one that follows the MCP
        # authorization flow off to look for OAuth metadata that does not exist.
        with TestClient(build_app(tokens_file)) as client:
            response = client.post("/mcp", json={})
        assert "www-authenticate" not in response.headers

    @pytest.mark.parametrize(
        "path",
        [
            "/.well-known/oauth-protected-resource",
            "/.well-known/oauth-protected-resource/mcp",
            "/.well-known/oauth-authorization-server",
            "/nope",
        ],
    )
    def test_unserved_paths_are_not_found_not_unauthorized(self, tokens_file, path):
        # 404 lets a client conclude there is no OAuth metadata and fall back to
        # its configured token. 401 left it unable to either discover or rule out
        # OAuth, so it gave up before trying the token at all.
        with TestClient(build_app(tokens_file)) as client:
            response = client.get(path)
        assert response.status_code == 404

    def test_an_unserved_path_discloses_nothing(self, tokens_file):
        with TestClient(build_app(tokens_file)) as client:
            response = client.get("/.well-known/oauth-protected-resource")
        assert response.status_code == 404
        assert "startaste" not in response.text.lower()

    def _init_body(self):
        return {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "probe", "version": "0"},
            },
        }

    def _post_init(self, app, host):
        # TestClient defaults to Host: testserver, so set it explicitly — the
        # whole point here is which Host header the transport will accept.
        with TestClient(app) as client:
            return client.post(
                "/mcp",
                json=self._init_body(),
                headers={
                    "Authorization": "Bearer good-token",
                    "Accept": "application/json, text/event-stream",
                    "Host": host,
                },
            )

    def test_proxied_public_host_is_accepted_when_declared(self, tokens_file):
        # Regression: the transport's DNS-rebinding defence allowed only
        # loopback, so behind an HTTPS reverse proxy every request came back
        # 421 Invalid Host header.
        app = build_app(tokens_file, allowed_hosts=["taste.example.com"])
        response = self._post_init(app, "taste.example.com")
        assert response.status_code == 200

    def test_proxied_public_host_with_a_port_is_accepted(self, tokens_file):
        app = build_app(tokens_file, allowed_hosts=["taste.example.com"])
        response = self._post_init(app, "taste.example.com:443")
        assert response.status_code == 200

    def test_undeclared_host_is_still_refused(self, tokens_file):
        # The defence must still hold: widening the list is not disabling it.
        app = build_app(tokens_file, allowed_hosts=["taste.example.com"])
        response = self._post_init(app, "evil.example.net")
        assert response.status_code == 421

    def test_loopback_needs_no_declaration(self, tokens_file):
        app = build_app(tokens_file)
        response = self._post_init(app, "127.0.0.1:8766")
        assert response.status_code == 200

    def test_declared_host_is_also_an_allowed_origin(self, tokens_file):
        settings = transport_security(["taste.example.com"])
        assert "https://taste.example.com" in settings.allowed_origins
        assert "http://taste.example.com" in settings.allowed_origins

    def test_rebinding_protection_stays_enabled(self, tokens_file):
        assert transport_security(["taste.example.com"]).enable_dns_rebinding_protection is True

    def test_a_path_merely_prefixed_with_mcp_is_not_the_endpoint(self, tokens_file):
        # The guard matches "/mcp" and "/mcp/...", not any path starting with
        # those three letters.
        with TestClient(build_app(tokens_file)) as client:
            response = client.get("/mcpsomething")
        assert response.status_code == 404

    def test_mcp_with_a_wrong_token_is_rejected(self, tokens_file):
        with TestClient(build_app(tokens_file)) as client:
            response = client.post("/mcp", json={}, headers={"Authorization": "Bearer nope"})
        assert response.status_code == 401

    def test_mcp_with_a_valid_token_reaches_the_server(self, tokens_file):
        with TestClient(build_app(tokens_file)) as client:
            response = client.post("/mcp", json={}, headers={"Authorization": "Bearer good-token"})
        # Past authentication: the MCP layer rejects the empty body on its own
        # terms rather than the middleware returning 401.
        assert response.status_code != 401

    def test_no_usable_records_is_a_startup_error(self, tmp_path):
        path = tmp_path / "tokens.json"
        path.write_text("[]")
        with pytest.raises(SystemExit, match="no usable token records"):
            build_app(path)


class TestToolSurface:
    def test_exactly_the_expected_tools_with_descriptions(self):
        tools = asyncio.run(build_mcp().list_tools())
        assert {t.name for t in tools} == TOOLS
        assert all(t.description and t.description.strip() for t in tools)


class TestToolsAgainstData:
    @pytest.fixture(autouse=True)
    def file_database(self, tmp_database, isolated_paths):
        database.close()
        init_database()

    def test_tools_return_empty_results_on_an_empty_database(self):
        assert _call("search_stars", query="x")["items"] == []
        assert _call("search_upvotes", query="x")["items"] == []
        assert _call("top_topics")["items"] == []
        assert _call("top_languages")["items"] == []
        assert _call("top_domains")["items"] == []
        assert _call("overview")["sources"]

    def test_search_and_aggregate_over_seeded_data(self):
        GithubStar.create(_id="1")
        GithubStar.save_doc({
            "id": "1", "time": "1700000000",
            "repo": {"full_name": "altsem/gitu", "description": "a git TUI",
                     "language": "Rust", "topics": ["git", "tui"]},
        })
        HnStory.create(_id="10")
        HnStory.save_doc({
            "id": "10", "time": "1700000000", "title": "Gitu is nice",
            "url": "https://example.com/x", "type": "story",
        })

        assert _call("search_stars", query="gitu")["items"][0]["full_name"] == "altsem/gitu"
        assert _call("search_upvotes", query="gitu")["items"][0]["id"] == "10"
        assert _call("top_topics")["items"][0]["count"] == 1
        assert _call("top_languages")["items"][0]["name"] == "Rust"
        assert _call("top_domains")["items"][0]["name"] == "example.com"

    def test_limit_is_respected_and_truncation_reported(self):
        for i in range(4):
            GithubStar.create(_id=str(i))
            GithubStar.save_doc({
                "id": str(i), "time": "1700000000",
                "repo": {"full_name": f"o/r{i}", "description": "shared word"},
            })
        result = _call("search_stars", query="shared", limit=2)
        assert len(result["items"]) == 2
        assert result["total"] == 4
        assert result["truncated"] is True

    def test_get_item_found_and_not_found(self):
        GithubStar.create(_id="1")
        GithubStar.save_doc({"id": "1", "time": "1700000000", "repo": {"full_name": "a/b"}})
        assert _call("get_item", source="github", item_id="1")["found"] is True
        missing = _call("get_item", source="github", item_id="404")
        assert missing["found"] is False
        assert "404" in missing["reason"]
