"""Offline checks of the MCP layer; the API itself is faked with httpx.MockTransport."""
import asyncio
import json

import httpx
import pytest
from mcp.server.mcpserver.exceptions import ToolError

from brihi_mcp import server


def run(coro):
    return asyncio.run(coro)


def fake(handler, **kw):
    return server.Brihi(base="http://brihi.test", transport=httpx.MockTransport(handler), **kw)


def test_tools_listed():
    names = {t.name for t in run(server.mcp.list_tools())}
    assert {"lookup_zone", "list_lands", "irrigation_advice", "fertilizer_advice", "variety_advice"} <= names


def test_land_tool_without_account_says_what_to_set(monkeypatch):
    monkeypatch.setattr(server, "brihi", fake(lambda r: httpx.Response(200, json=[]), token=None))
    with pytest.raises(ToolError, match="BRIHI_TOKEN"):
        run(server.list_lands())


def test_list_is_wrapped_and_token_sent(monkeypatch):
    seen = {}

    def handler(r):
        seen["auth"] = r.headers.get("authorization")
        return httpx.Response(200, json=[{"id": "a"}])

    monkeypatch.setattr(server, "brihi", fake(handler, token="t1"))
    assert run(server.list_lands()) == {"lands": [{"id": "a"}]}
    assert seen["auth"] == "Bearer t1"


def test_expired_token_signs_in_again(monkeypatch):
    calls = []

    def handler(r):
        calls.append(r.url.path)
        if r.url.path == "/auth/login":
            assert json.loads(r.content) == {"phone": "p", "password": "pw"}
            return httpx.Response(200, json={"access_token": "fresh"})
        if r.headers["authorization"] == "Bearer old":
            return httpx.Response(401, json={"detail": "expired"})
        return httpx.Response(200, json={"advice": "ok"})

    monkeypatch.setattr(server, "brihi", fake(handler, token="old", phone="p", password="pw"))
    assert run(server.irrigation_advice("L1")) == {"advice": "ok"}
    assert calls == ["/lands/L1/advice/irrigation", "/auth/login", "/lands/L1/advice/irrigation"]


def test_api_error_detail_reaches_the_model(monkeypatch):
    monkeypatch.setattr(server, "brihi", fake(lambda r: httpx.Response(422, json={"detail": "no active crop cycle"}), token="t"))
    with pytest.raises(ToolError, match="422: no active crop cycle"):
        run(server.irrigation_advice("L1"))
