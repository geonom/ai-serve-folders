"""The folders the owner opened for agents: folders.json next to the plugin (0600, never in git), changed only on the
plugin's own page. Agents see each folder by its label. Every use checks the folder again (folders_plugin/policy.py):
a folder replaced by a link to somewhere forbidden afterwards is refused then. Tests: tests/test_folders.py."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from folders_plugin.policy import Refused, check_folder

MAX_FOLDERS = 50


@dataclass(frozen=True)
class Folder:
    label: str
    path: str


class FolderBook:
    def __init__(self, file: Path, home: Path | None = None):
        self.file = Path(file)
        self.home = home

    def all(self) -> list[Folder]:
        if not self.file.exists():
            return []
        data = json.loads(self.file.read_text(encoding="utf-8"))
        return [Folder(f["label"], f["path"]) for f in data.get("folders", [])]

    def _save(self, folders: list[Folder]) -> None:
        tmp = self.file.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"folders": [f.__dict__ for f in folders]}, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.file)

    def add(self, path: str) -> Folder:
        real = check_folder(path, home=self.home)
        folders = self.all()
        if any(Path(f.path) == real for f in folders):
            raise Refused("this folder is already open")
        if len(folders) >= MAX_FOLDERS:
            raise Refused(f"at most {MAX_FOLDERS} folders")
        labels = {f.label for f in folders}
        label, n = real.name, 2
        while label in labels:
            label, n = f"{real.name} {n}", n + 1
        folder = Folder(label, str(real))
        self._save([*folders, folder])
        return folder

    def remove(self, label: str) -> bool:
        folders = self.all()
        rest = [f for f in folders if f.label != label]
        if len(rest) == len(folders):
            return False
        self._save(rest)
        return True

    def real(self, label: str) -> Path:
        """The folder's real place now, checked again; Refused for unknown labels."""
        folder = next((f for f in self.all() if f.label == label), None)
        if folder is None:
            names = ", ".join(f.label for f in self.all()) or "none -- the owner opens folders on the plugin's page"
            raise Refused(f"no opened folder named {label!r} (opened: {names})")
        return check_folder(folder.path, home=self.home)
