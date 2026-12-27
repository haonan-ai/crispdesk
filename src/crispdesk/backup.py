"""SHA-256 verified atomic backup snapshots and lossless rollback for crispdesk."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def backups_root(home_dir: Path | None = None) -> Path:
    base = Path.home() if home_dir is None else home_dir
    return base / ".local" / "share" / "crispdesk" / "backups"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_snapshot(
    files: list[Path],
    *,
    gsettings_records: list[dict[str, str]] | None = None,
    home_dir: Path | None = None,
    label: str = "fix",
) -> Path:
    """Persist exact pre-change file contents + SHA-256 checksums + gsettings values."""
    root = backups_root(home_dir)
    root.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snap_id = f"{ts}-{label}"
    snap_dir = root / snap_id
    idx = 1
    while snap_dir.exists():
        snap_id = f"{ts}-{label}-{idx}"
        snap_dir = root / snap_id
        idx += 1
    snap_dir.mkdir(parents=True)
    blobs_dir = snap_dir / "files"
    blobs_dir.mkdir()

    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, path in enumerate(files):
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        if path.is_file():
            raw = path.read_bytes()
            rel_blob = f"{i:03d}_{path.name}"
            (blobs_dir / rel_blob).write_bytes(raw)
            entries.append(
                {
                    "path": key,
                    "existed": True,
                    "blob": rel_blob,
                    "sha256": _sha256_bytes(raw),
                    "size": len(raw),
                }
            )
        else:
            entries.append({"path": key, "existed": False, "blob": "", "sha256": "", "size": 0})

    manifest = {
        "schema_version": 1,
        "snapshot_id": snap_id,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "label": label,
        "files": entries,
        "gsettings": gsettings_records or [],
    }
    (snap_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return snap_dir


def list_snapshots(home_dir: Path | None = None) -> list[dict[str, Any]]:
    root = backups_root(home_dir)
    if not root.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for d in sorted(root.iterdir(), reverse=True):
        mf = d / "manifest.json"
        if mf.is_file():
            try:
                data = json.loads(mf.read_text(encoding="utf-8"))
                out.append(
                    {
                        "snapshot_id": data.get("snapshot_id", d.name),
                        "created_at": data.get("created_at", ""),
                        "label": data.get("label", ""),
                        "file_count": len(data.get("files") or []),
                        "gsettings_count": len(data.get("gsettings") or []),
                        "path": str(d),
                    }
                )
            except (OSError, json.JSONDecodeError):
                continue
    return out


def restore_snapshot(
    snapshot_id: str = "latest",
    *,
    home_dir: Path | None = None,
    run_side_effects: bool = True,
) -> dict[str, Any]:
    """Verify SHA-256 checksums and atomically restore backed-up files and gsettings."""
    snaps = list_snapshots(home_dir)
    if not snaps:
        raise FileNotFoundError("No crispdesk backup snapshots found.")

    if snapshot_id == "latest":
        chosen = snaps[0]
    else:
        chosen = next((s for s in snaps if s["snapshot_id"] == snapshot_id), None)
        if chosen is None:
            raise FileNotFoundError(f"Backup snapshot not found: {snapshot_id}")

    snap_dir = Path(chosen["path"])
    manifest = json.loads((snap_dir / "manifest.json").read_text(encoding="utf-8"))
    blobs_dir = snap_dir / "files"

    # Phase 1: Verify every blob's SHA-256 before mutating anything on disk!
    for entry in manifest.get("files") or []:
        if entry.get("existed"):
            bpath = blobs_dir / entry["blob"]
            if not bpath.is_file():
                raise ValueError(f"Backup blob missing: {bpath}")
            actual = _sha256_bytes(bpath.read_bytes())
            if actual != entry.get("sha256"):
                raise ValueError(f"SHA-256 tamper/corruption detected in backup blob {entry['blob']}")

    # Phase 2: Restore or remove files
    restored_files = 0
    removed_files = 0
    for entry in manifest.get("files") or []:
        target = Path(entry["path"])
        if entry.get("existed"):
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(f".{target.name}.crispdesk_restore_{os.getpid()}")
            tmp.write_bytes((blobs_dir / entry["blob"]).read_bytes())
            os.replace(tmp, target)
            restored_files += 1
        else:
            if target.is_file() or target.is_symlink():
                target.unlink()
                removed_files += 1

    # Phase 3: Restore gsettings & refresh font cache
    restored_gsettings = 0
    if run_side_effects:
        if shutil.which("gsettings"):
            for gs in manifest.get("gsettings") or []:
                schema, key, prev = gs.get("schema", ""), gs.get("key", ""), gs.get("prev", "")
                if schema and key and prev:
                    subprocess.run(["gsettings", "set", schema, key, prev], capture_output=True, check=False)
                    restored_gsettings += 1
        if shutil.which("fc-cache"):
            subprocess.run(["fc-cache", "-f"], capture_output=True, check=False)

    return {
        "snapshot_id": manifest["snapshot_id"],
        "restored_files": restored_files,
        "removed_files": removed_files,
        "restored_gsettings": restored_gsettings,
    }
