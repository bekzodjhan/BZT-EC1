"""The archive must stay complete and syntactically intact without ever being executed."""
import py_compile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive"
GENERATIONS = ("theory/bztp", "theory/bztx", "qdi/bztqdi")
PROVENANCE = ("Bekzodjon-Teoriyasi", "Bekzodjon-BZT-X-QDI", "33be259", "dcba259")


def test_every_generation_is_present():
    for rel in GENERATIONS:
        path = ARCHIVE / rel
        assert path.is_dir(), f"{rel} is missing from the archive"
        assert any(path.glob("*.py")), f"{rel} has no source"
    assert (ARCHIVE / "README.md").is_file()


def test_readme_records_provenance():
    text = (ARCHIVE / "README.md").read_text()
    for needle in PROVENANCE:
        assert needle in text, f"provenance {needle} is not recorded"


def test_archived_python_compiles():
    """Compile only: importing these modules would hit numpy, urllib and subprocess."""
    files = sorted(ARCHIVE.rglob("*.py"))
    assert len(files) >= 40, f"only {len(files)} archived modules found"
    with tempfile.TemporaryDirectory() as tmp:
        for path in files:
            py_compile.compile(str(path), cfile=str(Path(tmp) / "out.pyc"), doraise=True)


def test_no_bytecode_or_oversized_files_in_the_archive():
    for path in ARCHIVE.rglob("*"):
        assert path.name != "__pycache__", f"{path} should not be committed"
        assert path.suffix != ".pyc", f"{path} should not be committed"
        if path.is_file():
            assert path.stat().st_size < 2_000_000, f"{path} is too large to vendor"


def test_archive_is_not_imported_by_the_package():
    for path in (ROOT / "modules").rglob("*.py"):
        text = path.read_text()
        assert "archive" not in text, f"{path} imports the archive"
