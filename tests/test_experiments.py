"""Experiment records are the audit trail; they must be complete and immutable."""
import json
import shutil
import tempfile
from pathlib import Path

import pytest

from experiments import list_records, load, record, verify
from experiments.recorder import REQUIRED


@pytest.fixture()
def tmp_root():
    path = Path(tempfile.mkdtemp())
    yield path
    shutil.rmtree(path, ignore_errors=True)


def _record(root, **kw):
    args = dict(hypothesis="h", method="m", metrics={"x": 1}, result_status="reproduced",
                limitations="none", decision="accept")
    args.update(kw)
    return record("unit-test", root=root, **args)


def test_record_contains_every_required_field(tmp_root):
    path = _record(tmp_root)
    data = json.loads(path.read_text())
    for field_name in REQUIRED:
        assert field_name in data, field_name
    assert data["result_status"] == "reproduced"


def test_record_never_overwrites_history(tmp_root, monkeypatch):
    import experiments.recorder as rec
    monkeypatch.setattr(rec, "new_id", lambda name: "fixed-id")
    _record(tmp_root)
    with pytest.raises(FileExistsError):
        _record(tmp_root)


def test_verify_passes_on_a_good_record(tmp_root):
    """A record from a dirty worktree is flagged on purpose; nothing else may be."""
    _record(tmp_root)
    problems = verify(tmp_root)
    assert all("dirty tree" in p for p in problems)


def test_verify_flags_a_missing_field(tmp_root):
    path = _record(tmp_root)
    data = json.loads(path.read_text())
    del data["limitations"]
    path.write_text(json.dumps(data))
    problems = verify(tmp_root)
    assert any("missing limitations" in p for p in problems)


def test_verify_flags_a_bad_status(tmp_root):
    path = _record(tmp_root)
    data = json.loads(path.read_text())
    data["result_status"] = "looks-fine"
    path.write_text(json.dumps(data))
    assert any("bad result_status" in p for p in verify(tmp_root))


def test_bad_status_is_refused(tmp_root):
    with pytest.raises(ValueError):
        _record(tmp_root, result_status="great")


def test_list_and_load(tmp_root):
    path = _record(tmp_root)
    rows = list_records(tmp_root)
    assert len(rows) == 1 and rows[0]["experiment_id"] == path.stem
    assert load(path.stem, tmp_root)["hypothesis"] == "h"
