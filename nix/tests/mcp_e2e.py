import asyncio
import json
import sqlite3
import sys

import httpx2
from mcp.client import ClientSession
from mcp.client.streamable_http import streamable_http_client

BASE = "http://127.0.0.1:8766"
DB = "/var/lib/startaste/startaste.db"
TOOLS = {
    "overview", "search_stars", "search_upvotes", "get_item",
    "top_languages", "top_topics", "top_domains",
}


def seed(db):
    star = {"id": "1", "repo": {"full_name": "demo/gitu"}}
    story = {"id": "10", "title": "Gitu is nice", "type": "story"}
    with db:
        db.execute("INSERT INTO github_star (_id, body) VALUES ('1', ?)", (json.dumps(star),))
        db.execute("INSERT INTO hn_story (_id, body) VALUES ('10', ?)", (json.dumps(story),))


def snapshot(db):
    return [db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
            for table in ("github_star", "hn_story", "hn_comment")]


async def check_auth(http):
    health = await http.get(BASE + "/healthz")
    assert health.status_code == 200 and health.json() == {"status": "ok"}
    request = {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "probe", "version": "1"}},
    }
    for auth in ({}, {"Authorization": "Bearer invalid"}):
        response = await http.post(BASE + "/mcp", json=request, headers=auth)
        assert response.status_code == 401, response
        assert response.json() == {"error": "unauthorized"}
        assert "www-authenticate" not in response.headers


async def call(session, name, **args):
    result = await session.call_tool(name, args)
    assert not result.is_error, result.content
    assert len(result.content) == 1 and result.content[0].type == "text"
    return json.loads(result.content[0].text)


async def check_session(session):
    await session.initialize()
    tools = (await session.list_tools()).tools
    assert {tool.name for tool in tools} == TOOLS and len(tools) == len(TOOLS)
    assert all(tool.description and tool.description.strip() for tool in tools)
    overview = await call(session, "overview")
    counts = {src["name"]: src["counts"] for src in overview["sources"]}
    assert counts == {"github": {"star": 1}, "hn": {"story": 1, "comment": 0}}, counts
    stars = await call(session, "search_stars", query="gitu")
    assert [row["full_name"] for row in stars["items"]] == ["demo/gitu"], stars
    stories = await call(session, "search_upvotes", query="gitu")
    assert [row["id"] for row in stories["items"]] == ["10"], stories


async def run():
    async with httpx2.AsyncClient(trust_env=False) as http:
        await check_auth(http)
        http.headers["Authorization"] = "Bearer test-token"
        async with streamable_http_client(BASE + "/mcp", http_client=http) as streams:
            async with ClientSession(*streams) as session:
                await check_session(session)


if __name__ == "__main__":
    if sys.argv[1:] == ["seed"]:
        seed(sqlite3.connect(DB))
    else:
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        before = snapshot(db)
        assert list(map(len, before)) == [1, 1, 0]
        asyncio.run(asyncio.wait_for(run(), timeout=30))
        assert snapshot(db) == before
