"""Looking into the opened folders: list a folder, find files by name (and words in text files), read a text file,
take a picture or PDF to hand on. Only through FolderBook + policy.resolve; hidden files are never shown. Nothing here
writes, moves or deletes. Tests: tests/test_reading.py."""
from __future__ import annotations

import fnmatch
import hashlib
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from folders_plugin.folders import FolderBook
from folders_plugin.policy import Refused, resolve, visible

MAX_LIST = 500
MAX_VISITED = 50_000          # entries a search looks at, at most
SEARCH_SECONDS = 10.0
MAX_TEXT_BYTES = 10 * 1024 * 1024
MAX_GREP_BYTES = 2 * 1024 * 1024
MAX_FILE_BYTES = 20 * 1024 * 1024
FILE_KINDS = (  # judged by the first bytes, not the name
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"%PDF-", "application/pdf"),
)


@dataclass(frozen=True)
class Taken:
    name: str
    mime: str
    data: bytes
    sha256: str
    url: str          # where it came from, as "<folder label>/<path>"


def _when(st: os.stat_result) -> str:
    return datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat(timespec="seconds")


def file_kind(head: bytes) -> Optional[str]:
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return next((mime for magic, mime in FILE_KINDS if head.startswith(magic)), None)


def looks_like_text(head: bytes) -> bool:
    return b"\x00" not in head[:8192]


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def list_folder(book: FolderBook, label: Optional[str] = None, path: str = "") -> dict:
    if not label:
        return {"folders": [{"label": f.label} for f in book.all()],
                "hint": "name one of these folders (label) to look inside"}
    root = book.real(label)
    target = resolve(root, path)
    if not target.is_dir():
        raise Refused("this is not a folder")
    entries, truncated = [], False
    with os.scandir(target) as it:
        for e in sorted(it, key=lambda e: (not e.is_dir(follow_symlinks=False), e.name.lower())):
            if not visible(e.name):
                continue
            try:
                inner = resolve(root, str(Path(path) / e.name))
            except Refused:
                continue                      # a link leading outside: not shown
            if len(entries) >= MAX_LIST:
                truncated = True
                break
            st = inner.stat()
            entries.append({"name": e.name, "type": "folder" if inner.is_dir() else "file",
                            **({} if inner.is_dir() else {"bytes": st.st_size}), "modified": _when(st)})
    return {"folder": label, "path": str(Path(path)) if path else "", "entries": entries, "truncated": truncated}


def _matches(name: str, query: str) -> bool:
    if any(c in query for c in "*?["):
        return fnmatch.fnmatch(name.lower(), query.lower())
    return all(word in name.lower() for word in query.lower().split())


def find_files(book: FolderBook, query: str = "", label: Optional[str] = None, contains: Optional[str] = None,
               max_results: int = 30) -> dict:
    if not query.strip() and not (contains or "").strip():
        raise Refused("give a name (query) or words the file contains (contains)")
    labels = [label] if label else [f.label for f in book.all()]
    found, visited, started, stopped = [], 0, time.monotonic(), None
    needle = (contains or "").strip().lower()
    for lab in labels:
        root = book.real(lab)
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames[:] = sorted(d for d in dirnames if visible(d))
            for fn in sorted(filenames):
                visited += 1
                if visited > MAX_VISITED or time.monotonic() - started > SEARCH_SECONDS:
                    stopped = "the search looked at as much as it may; narrow it down (a folder, a better name)"
                    break
                if not visible(fn) or (query.strip() and not _matches(fn, query)):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, fn), root)
                try:
                    real = resolve(root, rel)
                except Refused:
                    continue
                if needle:
                    st = real.stat()
                    if st.st_size > MAX_GREP_BYTES:
                        continue
                    data = real.read_bytes()
                    if not looks_like_text(data) or needle not in _decode(data).lower():
                        continue
                st = real.stat()
                found.append({"folder": lab, "path": rel, "bytes": st.st_size, "modified": _when(st)})
                if len(found) >= max_results:
                    stopped = f"stopped at {max_results} results"
                    break
            if stopped:
                break
        if stopped:
            break
    return {"results": found, **({"note": stopped} if stopped else {})}


def read_file(book: FolderBook, label: str, path: str, max_chars: int = 20000, offset: int = 0) -> dict:
    real = resolve(book.real(label), path)
    if not real.is_file():
        raise Refused("this is not a file")
    if real.stat().st_size > MAX_TEXT_BYTES:
        raise Refused("the file is larger than 10 MB")
    data = real.read_bytes()
    if file_kind(data[:16]):
        raise Refused("a picture or PDF: hand it on with folder_take instead (then it can be looked at or read)")
    if not looks_like_text(data):
        raise Refused("not a text file (Office documents and other formats can't be read yet)")
    text = _decode(data)
    part = text[offset:offset + max_chars]
    return {"folder": label, "path": path, "text": part, "offset": offset, "chars": len(text),
            "truncated": offset + len(part) < len(text)}


def take_file(book: FolderBook, label: str, path: str) -> Taken:
    real = resolve(book.real(label), path)
    if not real.is_file():
        raise Refused("this is not a file")
    if real.stat().st_size > MAX_FILE_BYTES:
        raise Refused("the file is larger than 20 MB")
    data = real.read_bytes()
    mime = file_kind(data[:16])
    if mime is None:
        raise Refused("only pictures (JPEG, PNG, GIF, WebP) and PDFs can be handed on; text files: folder_read")
    return Taken(name=real.name, mime=mime, data=data, sha256=hashlib.sha256(data).hexdigest(),
                 url=f"{label}/{path}")
