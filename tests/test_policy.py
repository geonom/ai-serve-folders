"""Which folders the owner may open to agents, and how a path an agent names is resolved (folders_plugin/policy.py).
Security-relevant -- threat model in the module's docstring."""
import os

import pytest

from folders_plugin.policy import Refused, check_folder, resolve, visible


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home" / "me"
    (h / "Documents" / "Invoices").mkdir(parents=True)
    (h / ".ssh").mkdir()
    (h / ".config" / "app").mkdir(parents=True)
    return h


def test_a_folder_in_the_home_folder_is_fine(home):
    assert check_folder(str(home / "Documents"), home=home) == (home / "Documents").resolve()


@pytest.mark.parametrize("bad", ["/", "/etc", "/proc", "/dev", "/sys", "/usr", "/var", "/boot", "/bin", "/root",
                                 "/System", "/Library", "/private/etc"])
def test_system_folders_are_refused(home, bad):
    with pytest.raises(Refused):
        check_folder(bad, home=home)


def test_the_whole_home_folder_and_its_parents_are_refused(home):
    for bad in (home, home.parent, home.parent.parent):
        with pytest.raises(Refused):
            check_folder(str(bad), home=home)


def test_hidden_folders_are_refused(home):
    for bad in (home / ".ssh", home / ".config" / "app"):
        with pytest.raises(Refused):
            check_folder(str(bad), home=home)


def test_relative_missing_and_file_paths_are_refused(home):
    (home / "note.txt").write_text("x")
    for bad in ("Documents", str(home / "missing"), str(home / "note.txt"), "", "  "):
        with pytest.raises(Refused):
            check_folder(bad, home=home)


def test_a_link_to_a_forbidden_place_is_judged_by_its_target(home):
    os.symlink(home / ".ssh", home / "Documents" / "keys")
    os.symlink(home, home.parent / "all-of-me")
    for bad in (home / "Documents" / "keys", home.parent / "all-of-me"):
        with pytest.raises(Refused):
            check_folder(str(bad), home=home)


def test_resolving_stays_inside_the_folder(home):
    root = (home / "Documents").resolve()
    (root / "Invoices" / "2025.pdf").write_bytes(b"%PDF")
    assert resolve(root, "Invoices/2025.pdf") == root / "Invoices" / "2025.pdf"
    assert resolve(root, "") == root and resolve(root, ".") == root


@pytest.mark.parametrize("bad", ["../.ssh", "Invoices/../../.ssh", "/etc/passwd", "~/x", "a\x00b", ".hidden",
                                 "Invoices/.git/config"])
def test_escapes_absolute_and_hidden_paths_are_refused(home, bad):
    with pytest.raises(Refused):
        resolve((home / "Documents").resolve(), bad)


def test_a_link_inside_the_folder_pointing_outside_is_refused(home):
    root = (home / "Documents").resolve()
    os.symlink(home / ".ssh", root / "keys")
    (home / "secret.txt").write_text("x")
    os.symlink(home / "secret.txt", root / "Invoices" / "innocent.txt")
    for bad in ("keys", "keys/id_rsa", "Invoices/innocent.txt"):
        with pytest.raises(Refused):
            resolve(root, bad)


def test_visible_names():
    assert visible("Rechnung 2025.pdf") and visible("a")
    assert not visible(".env") and not visible(".git") and not visible("")
