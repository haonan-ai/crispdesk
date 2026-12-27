#!/usr/bin/env python3
"""Build a standalone zero-dependency `dist/crispdesk.pyz` zipapp executable."""

from __future__ import annotations

import shutil
import tempfile
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "crispdesk"
DIST = ROOT / "dist"


def build_zipapp() -> Path:
    DIST.mkdir(parents=True, exist_ok=True)
    target = DIST / "crispdesk.pyz"
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "stage"
        shutil.copytree(
            SRC,
            stage / "crispdesk",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
        zipapp.create_archive(
            stage,
            target=target,
            interpreter="/usr/bin/env python3",
            main="crispdesk.cli:main",
            compressed=True,
        )
    target.chmod(0o755)
    return target


if __name__ == "__main__":
    out = build_zipapp()
    print(f"Built {out} ({out.stat().st_size} bytes)")
