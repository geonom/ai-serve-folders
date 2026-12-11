"""Who may use the plugin's own page (it opens and closes folders): the owner at this computer only. Pure rule.
Tests: tests/test_page_guard.py.

- the connection comes from this computer (loopback);
- Host names this computer and the plugin's port -- a foreign name means DNS rebinding;
- an Origin, when sent, is this page itself -- else a foreign (or another local) page is posting here;
- Sec-Fetch-Site, when sent, is same-origin or none (typed address, bookmark) -- a foreign page's form sends
  cross-site even where it sends no Origin.
"""
from __future__ import annotations

from typing import Mapping, Optional

LOOPBACK = ("127.0.0.1", "::1", "::ffff:127.0.0.1")
NAMES = ("127.0.0.1", "localhost", "[::1]")


def page_problem(peer: Optional[str], headers: Mapping[str, str], port: int) -> Optional[str]:
    h = {k.lower(): v for k, v in headers.items()}
    if peer not in LOOPBACK:
        return "only at this computer"
    allowed_hosts = {f"{n}:{port}" for n in NAMES}
    if h.get("host", "").lower() not in allowed_hosts:
        return "unknown host name"
    origin = h.get("origin")
    if origin is not None and origin.lower() not in {f"http://{a}" for a in allowed_hosts}:
        return "a request from another page"
    if h.get("sec-fetch-site", "same-origin").lower() not in ("same-origin", "none"):
        return "a request from another page"
    return None
