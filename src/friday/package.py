"""friday package: the hand-over zip, built with zipfile (never git)."""
from __future__ import annotations

import zipfile
from pathlib import Path

from friday.util import today

INCLUDE_DIRS = ["src", "prompts", "config", "console", "tests", "docs", ".kilocode", ".vscode"]
INCLUDE_FILES = ["requirements.txt", ".env.example", ".gitignore", ".gitattributes", "pyproject.toml", "README.md",
                 ".kilocodemodes"]
EXCLUDE_PARTS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules", ".venv", "venv"}
EXCLUDE_TOP = {".env", "state", "evidence", "deliverables", "inputs_so_far", "dist", "build", ".git", ".friday_authoring"}


def excluded(rel: Path) -> bool:
    parts = rel.parts
    if not parts or parts[0] in EXCLUDE_TOP:
        return True
    if any(p in EXCLUDE_PARTS or p.endswith(".egg-info") for p in parts):
        return True
    name = rel.name
    return name == ".env" or (name.startswith(".env.") and name != ".env.example") or name.endswith((".pyc", ".tmp"))


def files_to_pack(root: Path) -> list[Path]:
    out = []
    for d in INCLUDE_DIRS:
        base = root / d
        if base.exists():
            out += [p for p in sorted(base.rglob("*")) if p.is_file() and not excluded(p.relative_to(root))]
    out += [root / f for f in INCLUDE_FILES if (root / f).is_file()]
    return out


def build(root: Path, out_dir: Path | None = None) -> Path:
    out_dir = out_dir or root / "dist"
    out_dir.mkdir(parents=True, exist_ok=True)
    zpath = out_dir / f"friday_harness_{today()}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files_to_pack(root):
            z.write(p, p.relative_to(root).as_posix())
    return zpath
