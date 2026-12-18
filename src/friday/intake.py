"""Problem-statement PDF intake.

Upload stores the file and splits headed use cases. Start activates those
cases so selection reads them instead of the workbook. Reset clears that.
"""
from __future__ import annotations

import re
from io import BytesIO
from typing import Any

from friday.paths import Paths
from friday.util import now_iso, read_json, write_json, write_text

HEAD = re.compile(
    r"(?im)^(?:#{1,3}\s*)?(?:case\s+([A-Za-z0-9]{1,3})|use\s*case\s+(\d+)|candidate\s+(\d+))\b[:\-.\s]*(.{0,140})$"
)
LOOSE = re.compile(
    r"(?i)(?:case\s+([A-Za-z0-9]{1,3})|use\s*case\s+(\d+)|candidate\s+(\d+))\b[:\-.\s]*([^\n]{0,140})"
)
MAX_BYTES = 15 * 1024 * 1024


class IntakeError(ValueError):
    pass


def _path(paths: Paths):
    return paths.state / "uploads" / "intake.json"


def load(paths: Paths) -> dict[str, Any] | None:
    return read_json(_path(paths), None)


def public(data: dict[str, Any] | None) -> dict[str, Any]:
    if not data:
        return {"uploaded": False, "pages": 0, "candidates": [], "active": False, "message": ""}
    candidates = [{"case_id": c["case_id"], "letter": c["letter"], "title": c["title"]} for c in data.get("candidates") or []]
    return {
        "uploaded": True,
        "pages": data.get("pages") or 0,
        "candidates": candidates,
        "active": bool(data.get("active")),
        "uploaded_at": data.get("uploaded_at"),
        "message": data.get("message") or "",
    }


def active_cases(paths: Paths) -> list[dict[str, Any]] | None:
    data = load(paths)
    if not data or not data.get("active"):
        return None
    cases = data.get("candidates") or []
    return cases or None


def newer_than(paths: Paths, selection: dict[str, Any] | None) -> bool:
    data = load(paths)
    if not data or not data.get("uploaded_at") or not selection:
        return False
    return str(data["uploaded_at"]) > str(selection.get("at") or "")


def split_pages(pages: list[str]) -> list[dict[str, Any]]:
    """Split headed cases. A heading is 'Case A', 'Use case 1', or 'Candidate 1'."""
    full = "\n\n".join(f"--- page {i} ---\n{text.strip()}" for i, text in enumerate(pages, start=1) if text and text.strip())
    matches = list(HEAD.finditer(full))
    if len(matches) < 2:
        matches = list(LOOSE.finditer(full))
    chunks: list[tuple[str, str, str]] = []
    if len(matches) >= 2:
        for i, match in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(full)
            letter = (match.group(1) or match.group(2) or match.group(3) or str(i + 1)).upper()
            title = " ".join((match.group(4) or "").split()) or f"Use case {letter}"
            chunks.append((letter, title, full[match.start():end].strip()))
    else:
        for i, text in enumerate(pages, start=1):
            lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
            if not lines:
                continue
            match = HEAD.match(lines[0])
            if not match:
                continue
            letter = (match.group(1) or match.group(2) or match.group(3) or str(i)).upper()
            title = " ".join((match.group(4) or "").split()) or f"Use case {letter}"
            chunks.append((letter, title, text.strip()))
    cases = []
    seen: dict[str, int] = {}
    for letter, title, body in chunks:
        base = "pdf-" + re.sub(r"[^a-z0-9]+", "-", letter.lower()).strip("-")
        if not base or base == "pdf-":
            base = f"pdf-{len(cases) + 1}"
        seen[base] = seen.get(base, 0) + 1
        case_id = base if seen[base] == 1 else f"{base}-{seen[base]}"
        cases.append({"case_id": case_id, "letter": letter[:8], "title": title[:180], "text": body})
    return cases


def _pages(data: bytes) -> list[str]:
    if not data.startswith(b"%PDF"):
        raise IntakeError("upload a PDF problem statement")
    if len(data) > MAX_BYTES:
        raise IntakeError("PDF is larger than 15 MB")
    try:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise IntakeError("this PDF is encrypted; upload an unlocked problem statement")
        return [(page.extract_text() or "") for page in reader.pages]
    except IntakeError:
        raise
    except Exception as e:  # noqa: BLE001 - tell the operator the file could not be read
        raise IntakeError(f"could not read the PDF: {e}") from e


def accept_pdf(paths: Paths, data: bytes) -> dict[str, Any]:
    pages = _pages(data)
    text_pages = [p for p in pages if p.strip()]
    if not text_pages:
        raise IntakeError("the PDF has no extractable text")
    cases = split_pages(pages)
    if len(cases) >= 2:
        message = f"{len(cases)} use cases found across {len(pages)} pages. Start sends them into selection."
    else:
        message = ("No headed use cases found. Each case needs a line such as 'Case A: title' or 'Use case 1: title'. "
                   "The file is saved. Start stays off until at least two cases are found.")
    dest = paths.state / "uploads" / "problem_statement.pdf"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    info = {
        "uploaded_at": now_iso(),
        "pages": len(pages),
        "file": "state/uploads/problem_statement.pdf",
        "active": False,
        "written": [],
        "message": message,
        "candidates": cases,
    }
    write_json(_path(paths), info)
    return info


def activate(paths: Paths) -> dict[str, Any]:
    data = load(paths)
    if not data or len(data.get("candidates") or []) < 2:
        raise IntakeError("upload a PDF with at least two headed use cases, then start")
    written = []
    for case in data["candidates"]:
        name = f"{case['case_id']}.md"
        if not re.fullmatch(r"pdf-[a-z0-9-]{1,24}\.md", name):
            raise IntakeError(f"refusing case id {case['case_id']}")
        write_text(paths.context / "cases" / name, f"# Case {case['letter']}: {case['title']}\n\n{case['text']}\n")
        written.append(name)
    data["active"] = True
    data["written"] = written
    write_json(_path(paths), data)
    return data


def deactivate(paths: Paths) -> None:
    data = load(paths)
    if not data:
        return
    for name in data.get("written") or []:
        if re.fullmatch(r"pdf-[a-z0-9-]{1,24}\.md", name):
            (paths.context / "cases" / name).unlink(missing_ok=True)
    data["active"] = False
    data["written"] = []
    write_json(_path(paths), data)


def titles(paths: Paths) -> dict[str, str] | None:
    cases = active_cases(paths)
    if not cases:
        return None
    return {c["case_id"]: c["title"] for c in cases}
