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


def test_open_a_folder_in_the_settings_then_agents_read_it(home):
    c = _client()
    r = c.put("/plugin/settings", json={"values": {"folders": [str(home / "Notes")]}})
    assert r.status_code == 200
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


def test_there_is_no_page_of_its_own_any_more(home):
    assert _client().get("/").status_code == 404
    assert _client("192.168.1.9").post("/mcp", json={}).status_code == 403


def test_the_tool_descriptions_name_the_open_folders_and_an_empty_search_says_how_to_go_on(home):
    c = _client()
    A.BOOK.add(str(home / "Notes"))
    tools = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
    assert all("Open folders now: 'Notes'." in t["description"] for t in tools)
    empty = _call(c, "folder_find", {"query": "*Notes*"})["structuredContent"]
    assert empty["results"] == [] and "folder_list" in empty["next"] and "'Notes'" in empty["next"]


def test_settings_in_ai_serves_format_open_and_close_folders(home):
    c = _client()
    (home / "Pictures").mkdir()
    assert c.get("/plugin/status").json()["settings"] == "/plugin/settings"
    assert c.get("/plugin/settings").json()["fields"][0]["value"] == []
    r = c.put("/plugin/settings", json={"values": {"folders": [str(home / "Notes"), str(home / "Pictures")]}})
    assert r.status_code == 200 and [f.label for f in A.BOOK.all()] == ["Notes", "Pictures"]
    r = c.put("/plugin/settings", json={"values": {"folders": [str(home / "Pictures")]}})
    assert [f.label for f in A.BOOK.all()] == ["Pictures"]


def test_a_forbidden_folder_in_the_list_changes_nothing(home):
    c = _client()
    r = c.put("/plugin/settings", json={"values": {"folders": [str(home / "Notes"), str(home)]}})
    assert r.status_code == 400 and "whole home folder" in r.json()["errors"]["folders"] and A.BOOK.all() == []
    assert "ganze Benutzerordner" in r.json()["errors_i18n"]["de"]["folders"]
    assert c.put("/plugin/settings", json={"values": {"folders": [str(home / "Notes")]}},
                 headers={"origin": "https://evil.example"}).status_code == 403
    assert _client("192.168.1.9").get("/plugin/settings").status_code == 403


def test_every_tool_says_it_reads_the_owners_files(home):
    tools = _client().post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
    assert all(t["personal"] is True and t["reads"] for t in tools)
