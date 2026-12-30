"""The benchmark protocol itself is code, so it gets tests.

Two things in it have bitten this project before: a manifest that omits the commit (so a number
cannot be traced to the tree that produced it), and a `git status` parse that loses a path. The
rename case is the one a naive parser gets wrong: `--porcelain=v1 -z` emits the source path as its
own NUL-separated entry with no status field.
"""

import pathlib
import subprocess

import pytest

from benchmarks import protocol


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture()
def repo(tmp_path):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / "tracked.txt").write_text("a\n")
    (tmp_path / "other.txt").write_text("b\n")
    (tmp_path / "old.txt").write_text("c\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "seed")
    return tmp_path


def test_dirty_paths_reports_modified_staged_and_untracked(repo):
    (repo / "tracked.txt").write_text("changed\n")
    (repo / "staged.txt").write_text("new\n")
    _git(repo, "add", "staged.txt")
    (repo / "untracked.txt").write_text("new\n")
    found = set(protocol.dirty_paths(repo))
    assert {"tracked.txt", "staged.txt", "untracked.txt"} <= found


def test_dirty_paths_survives_a_rename(repo):
    """A rename's source path must not appear as a bogus entry with a status glued on."""
    _git(repo, "mv", "old.txt", "new.txt")
    found = protocol.dirty_paths(repo)
    assert "new.txt" in found
    assert not any(entry.startswith(("R ", "R")) and entry != "new.txt" for entry in found)


def test_dirty_paths_is_empty_on_a_clean_tree(repo):
    assert protocol.dirty_paths(repo) == []


def test_manifest_names_the_tree_and_the_repeats():
    manifest = protocol.environment()
    for key in ("cpu", "cores", "os", "arch", "python", "timer", "repeats", "commit",
                "dirty_paths", "spec_sha256_16"):
        assert key in manifest, key
    assert int(manifest["repeats"]) >= 30
    assert len(manifest["spec_sha256_16"]) == 16


def test_time_repeats_warms_up_and_keeps_every_sample():
    calls = []
    stats = protocol.time_repeats(lambda: calls.append(1), repeats=4)
    assert stats["n"] == 4
    assert len(calls) == 5          # one untimed warmup, then four samples
    assert stats["min"] <= stats["median"] <= stats["max"]
