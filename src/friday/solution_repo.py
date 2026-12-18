"""The built-solution repository sits beside the harness. Frozen D1–D3 are copied in. Commits stay on that repo's own branch."""
from __future__ import annotations

import os
from pathlib import Path

CANONICAL = {
    "D1": "W1_Problem_and_success_snapshot.md",
    "D2": "W2_Architecture_options_and_decision.md",
    "D3": "W3_Future-state_solution_and_workflow.md",
}


class SolutionError(ValueError):
    pass


def solution_dir(root: Path) -> Path | None:
    env = os.environ.get("FRIDAY_SOLUTION")
    candidate = Path(env).resolve() if env else (root.parent / "solution").resolve()
    if (candidate / "VERSION").is_file():
        return candidate
    return None


def _document_href(root: Path, sol: Path, harness_rel: str, sol_rel: str) -> str:
    if harness_rel and (root / harness_rel).is_file():
        return f"/files/{harness_rel}"
    if sol_rel and (sol / sol_rel).is_file():
        return f"/solution/{sol_rel}"
    return ""


def snapshot(root: Path) -> dict[str, object]:
    sol = solution_dir(root)
    if sol is None:
        return {"present": False, "version": None, "files": [], "root_name": "solution",
                "frozen_ready": [], "published": [], "documents": []}
    files = []
    skip = {".git", "node_modules", ".next"}
    for path in sorted(sol.rglob("*")):
        if not path.is_file() or skip.intersection(path.parts):
            continue
        files.append(path.relative_to(sol).as_posix())
    version = (sol / "VERSION").read_text(encoding="utf-8").strip()
    frozen = [name for name in CANONICAL.values() if (root / "deliverables" / name).is_file()]
    published = [name for name in CANONICAL.values() if (sol / "artifacts" / name).is_file()]
    # The Solution view opens the running application first, then the written documents.
    documents: list[dict[str, str]] = [
        {"id": "LIVE", "label": "Built instance", "href": "http://127.0.0.1:3010/login", "kind": "html"},
    ]
    for key, label, harness_rel, sol_rel, kind in (
        ("W1", "W1 · Problem and success", f"deliverables/{CANONICAL['D1']}", f"artifacts/{CANONICAL['D1']}", "md"),
        ("W2", "W2 · Architecture decision", f"deliverables/{CANONICAL['D2']}", f"artifacts/{CANONICAL['D2']}", "md"),
        ("W3", "W3 · Future-state workflow", f"deliverables/{CANONICAL['D3']}", f"artifacts/{CANONICAL['D3']}", "md"),
        ("D4", "D4 · POC evidence", "deliverables/D4_POC_validation_evidence.md",
         "artifacts/D4_POC_validation_evidence.md", "md"),
        ("D5", "D5 · Delivery and risk", "deliverables/D5_Delivery_and_risk_plan.md",
         "artifacts/D5_Delivery_and_risk_plan.md", "md"),
        ("ARCH", "Architecture", "", "artifacts/architecture/case-b-returns-solution.html", "html"),
        ("DESIGN", "Design system", "", "artifacts/design-system/index.html", "html"),
        ("POC", "Application notes", "", "artifacts/recircle/README.md", "md"),
    ):
        href = _document_href(root, sol, harness_rel, sol_rel)
        if href:
            documents.append({"id": key, "label": label, "href": href, "kind": kind})
    return {"present": True, "version": version, "files": files, "root_name": sol.name,
            "frozen_ready": frozen, "published": published, "documents": documents}


def publish_frozen(root: Path, *, required: bool = False) -> list[str]:
    """Copy frozen D1–D3 markdown into solution/artifacts. Does not commit."""
    sol = solution_dir(root)
    if sol is None:
        if required:
            raise SolutionError("the solution repository is not beside this harness")
        return []
    written = []
    dest_root = sol / "artifacts"
    for name in CANONICAL.values():
        src = root / "deliverables" / name
        if not src.is_file():
            continue
        dest = dest_root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(src.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        written.append(f"artifacts/{name}")
    if required and not written:
        raise SolutionError("no frozen D1, D2, or D3 to copy into the solution repository")
    return written
