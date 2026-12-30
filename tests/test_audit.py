"""Phase 0 gate: the layout inventory must be clean, and the report must be fresh."""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_layout_inventory_agrees_across_languages():
    """Python, C and the specification must describe the same 32-bit layout."""
    result = subprocess.run([sys.executable, str(ROOT / "tools" / "layout_inventory.py")],
                            capture_output=True, text=True, cwd=ROOT)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_committed_report_is_current():
    """`reports/audit/LAYOUT_INVENTORY.md` is generated; a stale copy is a silent lie."""
    report = ROOT / "reports" / "audit" / "LAYOUT_INVENTORY.md"
    before = report.read_text()
    subprocess.run([sys.executable, str(ROOT / "tools" / "layout_inventory.py"), "--write"],
                   capture_output=True, text=True, cwd=ROOT, check=True)
    assert report.read_text() == before, "reports/audit/LAYOUT_INVENTORY.md is stale; regenerate it"
