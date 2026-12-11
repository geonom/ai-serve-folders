"""The opened folders (folders.py) and looking into them (reading.py)."""
import os
import stat

import pytest

from folders_plugin.folders import FolderBook
from folders_plugin.policy import Refused
from folders_plugin.reading import find_files, list_folder, read_file, take_file

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home" / "me"
    docs = h / "Documents"
    (docs / "Invoices").mkdir(parents=True)
    (docs / "Invoices" / "2025 Strom.pdf").write_bytes(b"%PDF-1.7 ...")
    (docs / "Invoices" / "notes.txt").write_text("Abschlag Strom: 84 Euro im Monat", encoding="utf-8")
    (docs / "photo.png").write_bytes(PNG)
    (docs / ".env").write_text("TOKEN=secret")
    (docs / ".git").mkdir()
    (docs / ".git" / "config").write_text("x")
    (h / ".ssh").mkdir()
    (h / ".ssh" / "id_rsa").write_text("KEY")
    (h / "Other").mkdir()
    (h / "Other" / "elsewhere.txt").write_text("Strom woanders")
    return h


@pytest.fixture
def book(tmp_path, home):
    b = FolderBook(tmp_path / "folders.json", home=home)
    b.add(str(home / "Documents"))
    return b


def test_the_book_is_private_and_labels_stay_unique(tmp_path, home, book):
    assert stat.S_IMODE(os.stat(tmp_path / "folders.json").st_mode) == 0o600
    (home / "x" / "Documents").mkdir(parents=True)
    assert book.add(str(home / "x" / "Documents")).label == "Documents 2"
    with pytest.raises(Refused):
        book.add(str(home / "Documents"))
    with pytest.raises(Refused):
        book.add(str(home))
    assert book.remove("Documents 2") and not book.remove("Documents 2")


def test_listing_shows_folders_then_files_without_hidden_ones(book):
    assert list_folder(book)["folders"] == [{"label": "Documents"}]
    names = [e["name"] for e in list_folder(book, "Documents")["entries"]]
    assert names == ["Invoices", "photo.png"]


def test_an_unknown_folder_names_the_opened_ones(book):
    with pytest.raises(Refused, match="Documents"):
        list_folder(book, "Home")


def test_finding_by_name_and_by_content_only_inside_opened_folders(book):
    by_name = find_files(book, "strom")
    assert [r["path"] for r in by_name["results"]] == ["Invoices/2025 Strom.pdf"]
    by_content = find_files(book, contains="abschlag")
    assert [r["path"] for r in by_content["results"]] == ["Invoices/notes.txt"]
    assert find_files(book, "*.png")["results"][0]["path"] == "photo.png"
    assert find_files(book, "env")["results"] == [] and find_files(book, "config")["results"] == []


def test_a_link_inside_pointing_outside_is_neither_found_nor_read(home, book):
    os.symlink(home / "Other" / "elsewhere.txt", home / "Documents" / "shortcut.txt")
    os.symlink(home / ".ssh", home / "Documents" / "keys")
    assert find_files(book, "shortcut")["results"] == []
    assert "shortcut.txt" not in [e["name"] for e in list_folder(book, "Documents")["entries"]]
    for path in ("shortcut.txt", "keys/id_rsa"):
        with pytest.raises(Refused):
            read_file(book, "Documents", path)


def test_reading_text_in_parts(book):
    first = read_file(book, "Documents", "Invoices/notes.txt", max_chars=8)
    assert first["text"] == "Abschlag" and first["truncated"]
    rest = read_file(book, "Documents", "Invoices/notes.txt", offset=8)
    assert rest["text"].startswith(" Strom") and not rest["truncated"]


def test_pictures_and_pdfs_go_through_take_file(book):
    with pytest.raises(Refused, match="folder_take"):
        read_file(book, "Documents", "photo.png")
    taken = take_file(book, "Documents", "Invoices/2025 Strom.pdf")
    assert taken.mime == "application/pdf" and taken.url == "Documents/Invoices/2025 Strom.pdf"
    with pytest.raises(Refused, match="folder_read"):
        take_file(book, "Documents", "Invoices/notes.txt")


def test_hidden_files_cant_be_read_even_by_name(book):
    for path in (".env", ".git/config", "../.ssh/id_rsa"):
        with pytest.raises(Refused):
            read_file(book, "Documents", path)


def test_a_folder_swapped_for_a_link_later_is_refused(home, book):
    os.rename(home / "Documents", home / "Documents-old")
    os.symlink(home / ".ssh", home / "Documents")
    with pytest.raises(Refused):
        list_folder(book, "Documents")
