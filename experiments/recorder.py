"""Write one JSON record per experiment, with the environment that produced it.

A record is written once and never edited: `record()` refuses to overwrite an existing id, so a
re-run produces a second record and the history stays honest. `verify()` checks that every
record carries the fields a reader needs to judge it.
"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORDS_DIR = ROOT / "experiments" / "records"

STATUSES = ("reproduced", "not_reproduced", "inconclusive", "failed")

REQUIRED = ("experiment_id", "timestamp_utc", "agent", "git_commit", "dirty_tree",
            "hypothesis", "method", "environment", "parameters", "metrics", "result_status",
            "limitations", "decision")


def _git(*args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


ARTIFACT_PREFIXES = ("results/", "experiments/records/")


def git_state() -> tuple[str, bool, list[str]]:
    """(commit, dirty, dirty_paths).

    Only *code* counts as dirty: modifications under `results/` and `experiments/records/` are
    the artifacts a run produces, so regenerating them does not make the code unreproducible.
    The dirty paths are recorded anyway, so nothing is hidden.
    """
    commit = _git("rev-parse", "HEAD") or "unknown"
    changed = []
    for line in _git("status", "--porcelain").splitlines():
        if not line.strip():
            continue
        path = line[2:].lstrip()            # "XY path", also handles "?? path" and renames
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        changed.append(path.strip('"'))
    dirty_paths = [p for p in changed if not p.startswith(ARTIFACT_PREFIXES)]
    return commit, bool(dirty_paths), dirty_paths


def environment() -> dict:
    cpu = "unknown"
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        cpu = platform.processor() or "unknown"
    return {
        "cpu": cpu,
        "cores": os.cpu_count(),
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "python": platform.python_version(),
        "executable": sys.executable,
    }


def new_id(name: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in name.lower())[:40]
    return f"{stamp}-{slug}"


def record(name: str, *, hypothesis: str, method: str, metrics: dict,
           result_status: str = "inconclusive", dataset_id: str = "",
           dataset_checksum: str = "", parameters: dict | None = None,
           command: str = "", limitations: str = "", decision: str = "",
           artifacts: list[str] | None = None, agent: str = "openhands",
           root: Path | None = None) -> Path:
    if result_status not in STATUSES:
        raise ValueError(f"result_status must be one of {STATUSES}")
    root = Path(root or RECORDS_DIR)
    root.mkdir(parents=True, exist_ok=True)
    experiment_id = new_id(name)
    path = root / f"{experiment_id}.json"
    if path.exists():                                  # never overwrite history
        raise FileExistsError(path)
    commit, dirty, dirty_paths = git_state()
    payload = {
        "experiment_id": experiment_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "agent": agent,
        "git_commit": commit,
        "dirty_tree": dirty,
        "dirty_paths": dirty_paths,
        "hypothesis": hypothesis,
        "method": method,
        "dataset_id": dataset_id,
        "dataset_checksum": dataset_checksum,
        "environment": environment(),
        "parameters": parameters or {},
        "command": command,
        "metrics": metrics,
        "result_status": result_status,
        "limitations": limitations,
        "decision": decision,
        "artifacts": artifacts or [],
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=False, default=str) + "\n")
    return path


def load(experiment_id: str, root: Path | None = None) -> dict:
    root = Path(root or RECORDS_DIR)
    matches = sorted(root.glob(f"*{experiment_id}*.json"))
    if not matches:
        raise FileNotFoundError(experiment_id)
    return json.loads(matches[-1].read_text())


def list_records(root: Path | None = None) -> list[dict]:
    root = Path(root or RECORDS_DIR)
    out = []
    for path in sorted(root.glob("*.json")):
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError:
            out.append({"experiment_id": path.stem, "result_status": "corrupt"})
            continue
        out.append({
            "experiment_id": data.get("experiment_id", path.stem),
            "timestamp_utc": data.get("timestamp_utc", ""),
            "git_commit": (data.get("git_commit") or "")[:10],
            "result_status": data.get("result_status", "?"),
            "hypothesis": (data.get("hypothesis") or "")[:70],
        })
    return out


def verify(root: Path | None = None) -> list[str]:
    """Return a list of problems; an empty list means every record is complete."""
    root = Path(root or RECORDS_DIR)
    problems = []
    for path in sorted(root.glob("*.json")):
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            problems.append(f"{path.name}: invalid JSON ({exc})")
            continue
        for field_name in REQUIRED:
            if field_name not in data:
                problems.append(f"{path.name}: missing {field_name}")
        if data.get("result_status") not in STATUSES:
            problems.append(f"{path.name}: bad result_status {data.get('result_status')!r}")
        if data.get("dirty_tree") is True:
            problems.append(f"{path.name}: recorded from a dirty tree (metrics may not be "
                            f"reproducible from the commit)")
    return problems
