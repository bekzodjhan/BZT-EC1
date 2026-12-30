"""The registry is the contract: every format reachable, every gap visible."""
import pytest

import modules  # noqa: F401
from core import (Format, ModuleUnavailable, UnknownFormat, all_formats, describe_all, get,
                  names, register)


def test_every_expected_format_is_registered():
    assert set(names()) >= {"a21h14", "a21h14_n9", "p24", "q1616", "posit32"}


def test_every_name_the_c_harness_sweeps_exists_in_python():
    """F-A17: the two implementations must agree on the *names*, not only on the values."""
    from benchmarks.exhaustive import FORMATS

    assert not [name for name in FORMATS if name not in names()]


def test_legacy_formats_are_flagged_as_legacy():
    from modules.numeric import LEGACY_NAMES

    assert set(LEGACY_NAMES) == {"a21", "a21_fix", "a22", "a23", "a21h"}
    for name in LEGACY_NAMES:
        assert get(name).info.status == "legacy"


def test_statuses_are_declared():
    assert get("a21h14").info.status == "accept"
    assert get("a21h14_n9").info.status == "experimental"
    for name in ("p24", "q1616", "posit32"):
        assert get(name).info.status == "baseline"


def test_unknown_format_raises():
    with pytest.raises(UnknownFormat):
        get("does-not-exist")


def test_unavailable_module_raises_with_reason():
    with pytest.raises(ModuleUnavailable) as exc:
        get("bzt-p")
    assert "ZFP" in str(exc.value)


def test_describe_all_covers_available_and_unavailable():
    rows = describe_all()
    assert any(r["available"] for r in rows)
    unavailable = [r for r in rows if not r["available"]]
    assert {r["module"] for r in unavailable} >= {"compression", "ai"}
    assert all(r.get("reason") for r in unavailable)


def test_duplicate_registration_is_refused():
    fmt = get("a21h14")
    with pytest.raises(ValueError):
        register(fmt)
    assert register(fmt, replace=True) is fmt


def test_registry_only_holds_formats():
    with pytest.raises(TypeError):
        register(object())


def test_capabilities_reflect_the_format():
    assert get("a21h14").capabilities()["signed_zero"] is True
    assert get("a21h14").capabilities()["infinity"] is True
    assert get("q1616").capabilities()["signed_zero"] is False
    assert get("q1616").capabilities()["infinity"] is False
    assert get("posit32").capabilities()["infinity"] is False


def test_every_registered_format_implements_the_interface():
    for name, fmt in all_formats().items():
        assert isinstance(fmt, Format)
        assert fmt.info.bits == 32
        assert fmt.info.layout
        assert fmt.name == name
