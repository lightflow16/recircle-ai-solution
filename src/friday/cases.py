"""Slice the workbook HTML once: one text file per case, plus the exact D1-D5 specifications."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from friday.paths import stage_file
from friday.util import read_json, write_json, write_text

SKIP = {"svg", "script", "style", "defs"}
BLOCK = {"p", "div", "section", "details", "summary", "ul", "ol", "table", "thead", "tbody", "br"}


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0
        self.cells: list[str] | None = None
        self.cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4"):
            self.out.append("\n\n" + "#" * (int(tag[1]) + 1) + " ")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag == "tr":
            self.cells = []
        elif tag in ("td", "th"):
            self.cell = []
        elif tag in BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in ("td", "th") and self.cell is not None and self.cells is not None:
            self.cells.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.cells is not None:
            self.out.append("\n| " + " | ".join(self.cells) + " |")
            self.cells = None
        elif tag in ("h1", "h2", "h3", "h4", "p"):
            self.out.append("\n")
        elif tag == "span" and self.cell is None:
            self.out.append(" ")

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        if self.cell is not None:
            self.cell.append(data)
        else:
            self.out.append(re.sub(r"\s+", " ", data))


def to_text(fragment: str) -> str:
    p = _Text()
    p.feed(fragment)
    text = "".join(p.out)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


@dataclass
class Case:
    case_id: str
    letter: str
    title: str
    text: str


def _details_blocks(src: str) -> list[tuple[str, str]]:
    out = []
    for m in re.finditer(r'<details[^>]*class="case-panel[^"]*"[^>]*id="(case-[a-z0-9\-]+)"[^>]*>', src):
        start = m.start()
        depth, i = 0, start
        for t in re.finditer(r"</?details\b[^>]*>", src[start:]):
            depth += -1 if t.group(0).startswith("</") else 1
            if depth == 0:
                i = start + t.end()
                break
        out.append((m.group(1), src[start:i]))
    return out


def _react_data(src: str) -> dict | None:
    """The 11 Dec 2026 workbook is an offline React app: its cases and
    sections live as JSON in a <script> block, not as case-panel HTML."""
    import json

    for m in re.finditer(r"<script[^>]*>(.*?)</script>", src, re.S):
        body = m.group(1).strip()
        if not body.startswith("{"):
            continue
        try:
            data = json.loads(body)
        except ValueError:
            continue
        if isinstance(data, dict) and isinstance(data.get("cases"), list) and data["cases"]:
            return data
    return None


def _react_cases(data: dict) -> list[Case]:
    cases = []
    for row in data.get("cases") or []:
        slug = re.sub(r"[^a-z0-9]+", "-", str(row.get("slug") or "").lower()).strip("-")
        if not slug:
            continue
        title = html.unescape(str(row.get("title") or slug))
        head = "\n".join(
            str(row[k]) for k in ("domain", "category", "short") if row.get(k)
        )
        meta = row.get("meta") or []
        if isinstance(meta, list) and meta:
            head += "\n" + ", ".join(str(x) for x in meta)
        body = to_text(str(row.get("body") or ""))
        cases.append(Case(f"case-{slug}", str(row.get("letter") or "?"), title, f"{head}\n\n{body}"))
    return cases


def _react_d_specs(data: dict) -> dict[str, str]:
    for sec in data.get("sections") or []:
        if sec.get("id") == "deliverables":
            return _d_specs_from_text(to_text(str(sec.get("html") or "")))
    return {}


def slice_cases(src: str) -> list[Case]:
    data = _react_data(src)
    if data is not None:
        return _react_cases(data)
    cases = []
    for cid, block in _details_blocks(src):
        summ = re.search(r"<summary>(.*?)</summary>", block, re.S)
        stext = to_text(summ.group(1)) if summ else cid
        pill = re.search(r'class="pill">\s*Case\s+([A-Z0-9]+)', block)
        title = re.sub(r"\s*Case\s+[A-Z0-9]+\s*$", "", " ".join(stext.split()))
        cases.append(Case(cid, pill.group(1) if pill else "?", html.unescape(title), to_text(block)))
    return cases


def _section(src: str, heading_re: str) -> str:
    m = re.search(rf"<h2[^>]*>\s*{heading_re}.*?</h2>", src, re.S)
    if not m:
        return ""
    nxt = re.search(r"<h2[^>]*>", src[m.end():])
    return src[m.start(): m.end() + (nxt.start() if nxt else len(src))]


def _d_specs_from_text(text: str) -> dict[str, str]:
    specs: dict[str, str] = {}
    common = []
    for para in re.split(r"\n\s*\n|\n(?=[A-Z][a-z\-]+ (?:scope|requirement):)", text):
        if re.search(r"Quality-evaluation scope|Progression requirement|No fixed deliverable file format", para):
            common.append(" ".join(para.split()))
    for row in re.findall(r"^\| (D[1-5])\. (.+?) \|$", text, re.M):
        d, rest = row
        cells = [c.strip() for c in rest.split(" | ")]
        specs[d] = (f"{d}. {cells[0]}\nWhat to include: {cells[1] if len(cells) > 1 else ''}\n"
                    f"What done looks like: {cells[2] if len(cells) > 2 else ''}\n")
    tail = "\n".join(common)
    return {d: s + ("\nCommon rules:\n" + tail + "\n" if tail else "") for d, s in specs.items()}


def d_specs(src: str) -> dict[str, str]:
    data = _react_data(src)
    if data is not None:
        return _react_d_specs(data)
    sec = _section(src, r"\d+\.\s*Deliverables")
    return _d_specs_from_text(to_text(sec))


def extract(workbook: Path, context_dir: Path) -> dict[str, object]:
    """Slice once and cache; later calls read the cache."""
    index_path = context_dir / "cases" / "index.json"
    cached = read_json(index_path, None)
    if cached and cached.get("source_size") == workbook.stat().st_size:
        return cached
    src = workbook.read_text(encoding="utf-8")
    cases = slice_cases(src)
    if not cases:
        raise ValueError(f"no case panels found in {workbook.name}")
    specs = d_specs(src)
    missing = [d for d in ("D1", "D2", "D3", "D4", "D5") if d not in specs]
    if missing:
        raise ValueError(f"D specifications missing for {missing}")
    for c in cases:
        write_text(context_dir / "cases" / f"{c.case_id}.md", f"# Case {c.letter}: {c.title}\n\n{c.text}")
    for d, s in specs.items():
        write_text(context_dir / "d_specs" / f"{stage_file(d)}.md", s)
    index = {"source_size": workbook.stat().st_size,
             "cases": [{"case_id": c.case_id, "letter": c.letter, "title": c.title} for c in cases]}
    write_json(index_path, index)
    return index


def case_text(context_dir: Path, case_id: str) -> str:
    p = context_dir / "cases" / f"{case_id}.md"
    if not p.exists():
        raise FileNotFoundError(f"case slice {p} missing: run the extraction first")
    return p.read_text(encoding="utf-8")


def d_spec(context_dir: Path, d: str) -> str:
    return (context_dir / "d_specs" / f"{stage_file(d)}.md").read_text(encoding="utf-8")
