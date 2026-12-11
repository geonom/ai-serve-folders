"""Who may use the plugin's page, which opens folders (folders_plugin/page_guard.py). Only the owner at this computer:
a request from elsewhere, or a foreign web page in the owner's own browser (a form posting to 127.0.0.1 -- cross-site
request forgery, or DNS rebinding through a foreign host name) must not open ~/Documents to agents."""
import pytest

from folders_plugin.page_guard import page_problem

OK = {"host": "127.0.0.1:8102"}


def test_the_owner_at_this_computer():
    assert page_problem("127.0.0.1", OK, 8102) is None
    assert page_problem("::1", {"host": "localhost:8102", "origin": "http://localhost:8102",
                                "sec-fetch-site": "same-origin"}, 8102) is None


@pytest.mark.parametrize("peer", ["192.168.1.5", "100.64.0.2", "", None])
def test_other_computers(peer):
    assert page_problem(peer, OK, 8102)


@pytest.mark.parametrize("headers", [
    {"host": "evil.example:8102"},                                         # DNS rebinding
    {"host": "127.0.0.1:8102", "origin": "https://evil.example"},           # a foreign page's form or fetch
    {"host": "127.0.0.1:8102", "origin": "null"},
    {"host": "127.0.0.1:8102", "origin": "http://127.0.0.1:8030"},          # another local page
    {"host": "127.0.0.1:8102", "sec-fetch-site": "cross-site"},             # a foreign page, no Origin sent
    {"host": "127.0.0.1:8102", "sec-fetch-site": "same-site"},
    {},
])
def test_foreign_pages_and_names(headers):
    assert page_problem("127.0.0.1", headers, 8102)
