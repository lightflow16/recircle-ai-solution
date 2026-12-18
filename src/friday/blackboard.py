from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Callable

from friday.paths import Paths, stage_file
from friday.util import file_lock, now_iso, read_json, write_json, write_text

SCHEMA_VERSION = 2


class StaleVersion(RuntimeError):
    """The writer read an older version than the one on disk (HTTP 409 in the console)."""


class UnknownSchema(RuntimeError):
    pass


def _migrate_1_to_2(doc: dict[str, Any]) -> dict[str, Any]:
    doc.setdefault("data", {})
    doc["updated_at"] = doc.get("updated_at") or now_iso()
    doc["schema_version"] = 2
    return doc


MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {1: _migrate_1_to_2}


class Blackboard:
    def __init__(self, paths: Paths):
        self.paths = paths
        self.dir = paths.state / "blackboard"
        self.lock = paths.state / "locks" / "blackboard.lock"

    def _file(self, name: str) -> Path:
        return self.dir / f"{name}.json"

    def read(self, name: str) -> dict[str, Any]:
        doc = read_json(self._file(name))
        if doc is None:
            return {"schema_version": SCHEMA_VERSION, "version": 0, "data": {}}
        return self._migrate(doc)

    def _migrate(self, doc: dict[str, Any]) -> dict[str, Any]:
        v = int(doc.get("schema_version", 1))
        while v < SCHEMA_VERSION:
            if v not in MIGRATIONS:
                raise UnknownSchema(f"no migration from schema_version {v}")
            doc = MIGRATIONS[v](doc)
            v = doc["schema_version"]
        if v > SCHEMA_VERSION:
            raise UnknownSchema(f"schema_version {v} is newer than this harness ({SCHEMA_VERSION}); file left untouched")
        return doc

    def write(self, name: str, data: dict[str, Any], expected_version: int) -> dict[str, Any]:
        with file_lock(self.lock):
            current = self.read(name)
            if int(current["version"]) != int(expected_version):
                raise StaleVersion(f"{name}: read v{expected_version}, disk has v{current['version']}")
            doc = {"schema_version": SCHEMA_VERSION, "version": int(current["version"]) + 1,
                   "updated_at": now_iso(), "data": data}
            write_json(self._file(name), doc)
            return doc

    def update(self, name: str, fn: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
        cur = self.read(name)
        return self.write(name, fn(dict(cur["data"])), cur["version"])


class DeliverableStore:
    """Versioned deliverable drafts. Saves never overwrite; freeze copies a version to the canonical name."""

    def __init__(self, paths: Paths, deliverables_cfg: dict[str, Any]):
        self.paths = paths
        self.cfg = deliverables_cfg
        self.bb = Blackboard(paths)

    def _vdir(self, d: str) -> Path:
        return self.paths.deliverables / "versions" / stage_file(d)

    def index(self, d: str) -> dict[str, Any]:
        return self.bb.read(f"deliverable_{stage_file(d)}")

    def versions(self, d: str) -> list[dict[str, Any]]:
        return self.index(d)["data"].get("versions", [])

    def latest(self, d: str) -> dict[str, Any] | None:
        vs = self.versions(d)
        return vs[-1] if vs else None

    def text(self, d: str, version: int | None = None) -> str:
        vs = self.versions(d)
        if not vs:
            return ""
        v = vs[-1] if version is None else next(x for x in vs if x["version"] == version)
        return (self.paths.root / v["path"]).read_text(encoding="utf-8")

    def save(self, d: str, text: str, *, disposition: str, run_id: str | None = None,
             parent_version: int | None = None, expected_index_version: int | None = None,
             note: str = "") -> dict[str, Any]:
        with file_lock(self.paths.state / "locks" / f"deliv_{d}.lock"):
            idx = self.index(d)
            if expected_index_version is not None and expected_index_version != idx["version"]:
                raise StaleVersion(f"{d}: read index v{expected_index_version}, disk has v{idx['version']}")
            data = dict(idx["data"])
            vs = list(data.get("versions", []))
            n = (vs[-1]["version"] + 1) if vs else 1
            path = self._vdir(d) / f"v{n}.md"
            if path.exists():
                raise FileExistsError(f"refusing to overwrite {path}")
            write_text(path, text)
            entry = {"version": n, "path": path.relative_to(self.paths.root).as_posix(), "disposition": disposition,
                     "run_id": run_id, "parent_version": parent_version, "created_at": now_iso(),
                     "note": note, "reviews": []}
            vs.append(entry)
            data["versions"] = vs
            data.setdefault("frozen", None)
            self.bb.write(f"deliverable_{stage_file(d)}", data, idx["version"])
            return entry

    def attach_review(self, d: str, version: int, review: dict[str, Any]) -> None:
        def fn(data: dict[str, Any]) -> dict[str, Any]:
            for v in data.get("versions", []):
                if v["version"] == version:
                    v.setdefault("reviews", []).append(review)
            return data
        self.bb.update(f"deliverable_{stage_file(d)}", fn)

    def frozen(self, d: str) -> dict[str, Any] | None:
        return self.index(d)["data"].get("frozen")

    def canonical_path(self, d: str) -> Path:
        return self.paths.deliverables / f"{stage_file(d)}_{self.cfg[d]['slug']}.md"

    def freeze(self, d: str, version: int, operator: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        src = self.paths.root / next(v for v in self.versions(d) if v["version"] == version)["path"]
        dst = self.canonical_path(d)
        if dst.exists():
            archive = self.paths.deliverables / "versions" / stage_file(d) / f"canonical_before_v{version}_{now_iso().replace(':', '')}.md"
            shutil.copy2(dst, archive)
        shutil.copy2(src, dst)
        info = {"version": version, "operator": operator, "at": now_iso(), "path": dst.relative_to(self.paths.root).as_posix(), **(extra or {})}

        def fn(data: dict[str, Any]) -> dict[str, Any]:
            data["frozen"] = info
            return data
        self.bb.update(f"deliverable_{stage_file(d)}", fn)
        return info

    def unfreeze_all(self) -> None:
        for d in self.cfg:
            if self.index(d)["version"]:
                self.bb.update(f"deliverable_{stage_file(d)}", lambda data: {**data, "frozen": None})
