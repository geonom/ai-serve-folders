"""Which folders the owner may open to agents, and how a path an agent names is resolved. Pure rules, no reading of
contents. Tests: tests/test_policy.py.

Threat model: the paths come from a language model, which may have read a document or web page telling it what to
ask for ("read ~/.ssh/id_rsa", "../../.env"). So:
- only folders the owner opened on the plugin's page count; agents name a folder by its label and a path inside it;
- a folder may not be a system folder, the whole home folder, a parent of it, or hidden (any part starting with
  "."), judged by where it really is (links resolved) -- a link named "Documents/keys" to ~/.ssh is ~/.ssh;
- a path inside a folder is relative, without "..", "~", NUL or hidden parts, and after resolving every link it
  must still lie inside the folder's real place -- a link inside the folder pointing outside is refused;
- hidden files and folders (.env, .git, .ssh) are never listed or read.
"""
from __future__ import annotations

import os
from pathlib import Path, PurePosixPath

SYSTEM = ("/", "/bin", "/boot", "/dev", "/etc", "/lib", "/lib32", "/lib64", "/libx32", "/opt", "/proc", "/root",
          "/run", "/sbin", "/srv", "/sys", "/tmp", "/usr", "/var", "/snap",
          "/System", "/Library", "/Applications", "/private", "/Volumes", "/cores")


class Refused(ValueError):
    pass


def visible(name: str) -> bool:
    return bool(name) and not name.startswith(".")


def _inside(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def check_folder(path: str, home: Path | None = None) -> Path:
    """The real place of a folder the owner wants to open, or Refused."""
    raw = (path or "").strip()
    if not raw or not os.path.isabs(raw):
        raise Refused("give the folder's full path (e.g. /home/you/Documents)")
    real = Path(os.path.realpath(raw))
    if not real.is_dir():
        raise Refused("there is no folder at this path")
    home_real = Path(os.path.realpath(home or Path.home()))
    for system in SYSTEM:
        s = Path(system)
        if real == s or (s != Path("/") and _inside(real, s) and not _inside(real, home_real)):
            raise Refused("a system folder can't be opened")
    if _inside(home_real, real):
        raise Refused("the whole home folder can't be opened -- pick a folder inside it, e.g. Documents")
    if any(part.startswith(".") for part in real.parts[1:]):
        raise Refused("hidden folders (names starting with a dot) can't be opened")
    return real


def resolve(folder: Path, rel: str) -> Path:
    """The real place of `rel` inside an opened folder (whose real place is `folder`), or Refused."""
    rel = rel or ""
    if "\x00" in rel or rel.startswith(("/", "~", "\\")):
        raise Refused("give a path inside the folder, like Invoices/2025.pdf")
    parts = [p for p in PurePosixPath(rel.replace("\\", "/")).parts if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise Refused("'..' is not allowed: stay inside the folder")
    if any(not visible(p) for p in parts):
        raise Refused("hidden files and folders (names starting with a dot) can't be read")
    real = Path(os.path.realpath(folder.joinpath(*parts)))
    if not _inside(real, folder):
        raise Refused("this path leads outside the opened folder (through a link)")
    return real
