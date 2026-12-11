"""The plugin's HTTP side: MCP tools, the hand-over of a picture/PDF, and the owner's page with its guard."""
import os

import pytest
from fastapi.testclient import TestClient

from folders_plugin import app as A
from folders_plugin.folders import FolderBook

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home" / "me"
    (h / "Notes").mkdir(parents=True)
    (h / "Notes" / "todo.md").write_text("- Strom ablesen\n")
    (h / "Notes" / "map.png").write_bytes(PNG)
    monkeypatch.setattr(A, "BOOK", FolderBook(tmp_path / "folders.json", home=h))
    monkeypatch.setattr(A, "PORT", 8102)
    return h


def _client(peer="127.0.0.1"):
    return TestClient(A.app, client=(peer, 50000), base_url="http://127.0.0.1:8102")


def _call(c, name, args):
    r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                             "params": {"name": name, "arguments": args}})
    return r.json()["result"]


def test_open_a_folder_on_the_page_then_agents_read_it(home):
    c = _client()
    r = c.post("/folders/add", data={"path": str(home / "Notes")}, headers={"origin": "http://127.0.0.1:8102"})
    assert r.status_code == 200 and "Notes" in r.text           # followed the redirect to the page
    assert _call(c, "folder_list", {})["structuredContent"]["folders"] == [{"label": "Notes"}]
    read = _call(c, "folder_read", {"folder": "Notes", "path": "todo.md"})
    assert "Strom ablesen" in read["structuredContent"]["text"] and "instructions" in read["structuredContent"]["note"]
    found = _call(c, "folder_find", {"contains": "strom"})
    assert found["structuredContent"]["results"][0]["path"] == "todo.md"


def test_a_handed_on_picture_is_fetched_once_by_id(home):
    c = _client()
    A.BOOK.add(str(home / "Notes"))
    out = _call(c, "folder_take", {"folder": "Notes", "path": "map.png"})["structuredContent"]
    got = c.get(f"/files/{out['file']['id']}")
    assert got.status_code == 200 and got.content == PNG and got.headers["content-type"] == "image/png"
    assert c.get("/files/not-a-real-id-but-long-enough").status_code == 404
    assert _client("192.168.1.9").get(f"/files/{out['file']['id']}").status_code == 403


def test_refusals_come_back_as_tool_errors(home):
    c = _client()
    A.BOOK.add(str(home / "Notes"))
    for name, args in (("folder_read", {"folder": "Notes", "path": "../.."}),
                       ("folder_read", {"folder": "Home", "path": "x"}),
                       ("folder_take", {"folder": "Notes", "path": "todo.md"}),
                       ("folder_find", {}),
                       ("nope", {})):
        assert _call(c, name, args)["isError"] is True


def test_the_page_refuses_foreign_pages_and_other_computers(home):
    for headers in ({"origin": "https://evil.example"}, {"sec-fetch-site": "cross-site"}):
        r = _client().post("/folders/add", data={"path": str(home / "Notes")}, headers=headers)
        assert r.status_code == 403
    assert _client("192.168.1.9").get("/").status_code == 403
    assert _client("192.168.1.9").post("/mcp", json={}).status_code == 403
    assert A.BOOK.all() == []


def test_the_page_says_why_a_folder_cant_be_opened(home):
    r = _client().post("/folders/add", data={"path": str(home)})
    assert "whole home folder" in r.text and A.BOOK.all() == []


def test_the_tool_descriptions_name_the_open_folders_and_an_empty_search_says_how_to_go_on(home):
    c = _client()
    A.BOOK.add(str(home / "Notes"))
    tools = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
    assert all("Open folders now: 'Notes'." in t["description"] for t in tools)
    empty = _call(c, "folder_find", {"query": "*Notes*"})["structuredContent"]
    assert empty["results"] == [] and "folder_list" in empty["next"] and "'Notes'" in empty["next"]
