"""The CLI is the entry point users touch first; every command must work."""
import json

import pytest

import modules  # noqa: F401
from core.cli import main


def test_list_modules_shows_available_and_unavailable(capsys):
    assert main(["list-modules"]) == 0
    out = capsys.readouterr().out
    assert "a21h14" in out and "accept" in out
    assert "bzt-p" in out and "NO -" in out


def test_list_modules_json(capsys):
    assert main(["list-modules", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert {r["name"] for r in rows} >= {"a21h14", "p24", "bzt-p"}


def test_inspect_format(capsys):
    assert main(["inspect-format", "a21h14"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["bits"] == 32
    assert [f["field"] for f in info["layout"]] == ["sign", "class", "exponent", "payload"]
    assert info["capabilities"]["dyadic"] is True


def test_encode_decode_roundtrip(capsys):
    assert main(["encode", "a21h14", "1.0000001"]) == 0
    out = capsys.readouterr().out
    assert "0x0049AD7F" in out
    assert main(["decode", "a21h14", "0x49ad7f"]) == 0
    out = capsys.readouterr().out
    assert "1.0000000999" in out


def test_self_test_passes(capsys):
    assert main(["self-test"]) == 0
    out = capsys.readouterr().out
    assert "FAIL" not in out
    assert "SKIP" in out                                # unavailable modules are shown


def test_unknown_format_exits_nonzero(capsys):
    assert main(["encode", "nope", "1"]) == 1
    assert "UnknownFormat" in capsys.readouterr().err


def test_unavailable_format_exits_three(capsys):
    assert main(["decode", "bzt-p", "0"]) == 3
    assert "unavailable" in capsys.readouterr().err


def test_bad_value_exits_nonzero(capsys):
    assert main(["encode", "a21h14", "not-a-number"]) == 1
