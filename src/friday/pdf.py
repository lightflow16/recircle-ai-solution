"""V3 section 9.13 Overall Quality Report PDF: render with fpdf2, then reopen and verify."""
from __future__ import annotations

import os
import re
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from friday.gates import FINAL_LINE, SECTIONS, norm_verdict, report_without_score_block

FONT_CANDIDATES = [
    ("arial.ttf", "arialbd.ttf"),
    ("segoeui.ttf", "segoeuib.ttf"),
    ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
]
FONT_DIRS = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path("/usr/share/fonts/truetype/dejavu"),
             Path("/Library/Fonts")]
TOC_TITLE = "Table of contents"


def report_filename(d: str, slug: str, date: str) -> str:
    from friday.paths import stage_file
    return f"Overall_Quality_Report_{stage_file(d)}_{slug}_{date}.pdf"


FILENAME_RE = re.compile(r"^Overall_Quality_Report_W[1235]_[A-Za-z0-9_\-]+_\d{4}-\d{2}-\d{2}\.pdf$")


def _find_font() -> tuple[Path, Path] | None:
    for reg, bold in FONT_CANDIDATES:
        for d in FONT_DIRS:
            if (d / reg).exists() and (d / bold).exists():
                return d / reg, d / bold
    return None


def plain(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<!\w)\*(.+?)\*(?!\w)", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return text


@dataclass
class Block:
    kind: str  # heading, para, bullet, table
    text: str = ""
    level: int = 0
    rows: list[list[str]] = field(default_factory=list)


def parse_markdown(md: str) -> list[Block]:
    blocks: list[Block] = []
    lines = md.splitlines()
    i = 0
    in_code = False
    while i < len(lines):
        line = lines[i].rstrip()
        if line.strip().startswith("```"):
            in_code = not in_code
            i += 1
            continue
        if in_code:
            blocks.append(Block("para", line))
            i += 1
            continue
        if line.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                cells = [plain(c.strip()) for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    rows.append(cells)
                i += 1
            if rows:
                width = max(len(r) for r in rows)
                blocks.append(Block("table", rows=[r + [""] * (width - len(r)) for r in rows]))
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            blocks.append(Block("heading", plain(m.group(2)), len(m.group(1))))
        elif re.match(r"^\s*([-*]|\d+\.)\s+", line):
            blocks.append(Block("bullet", plain(re.sub(r"^\s*([-*]|\d+\.)\s+", "", line))))
        elif line.strip():
            blocks.append(Block("para", plain(line)))
        i += 1
    return blocks


def _is_section(text: str) -> str | None:
    for num, title in SECTIONS:
        if re.match(rf"^{re.escape(num)}\s+{re.escape(title.split()[0])}", text):
            return num
    return None


class _Renderer:
    def __init__(self, name: str, date: str):
        from fpdf import FPDF
        self.pdf = FPDF(format="A4")
        self.pdf.set_auto_page_break(True, margin=15)
        self.pdf.set_margins(15, 15, 15)
        font = _find_font()
        if font:
            self.pdf.add_font("Body", "", str(font[0]))
            self.pdf.add_font("Body", "B", str(font[1]))
            self.family = "Body"
            self.unicode = True
        else:
            self.family = "Helvetica"
            self.unicode = False
        self.name, self.date = name, date
        self.section_pages: dict[str, int] = {}

    def t(self, s: str) -> str:
        if self.unicode:
            return s
        return s.replace("—", "-").replace("–", "-").replace("’", "'").replace("“", '"').replace("”", '"') \
            .encode("latin-1", "replace").decode("latin-1")

    def font(self, size: float, bold: bool = False) -> None:
        self.pdf.set_font(self.family, "B" if bold else "", size)

    def title_page(self, overall_line: str) -> None:
        p = self.pdf
        p.add_page()
        self.font(20, True)
        p.ln(40)
        p.multi_cell(0, 10, self.t(f"Overall Quality Report — {self.name}"), new_x="LMARGIN", new_y="NEXT")
        self.font(12)
        p.ln(6)
        p.multi_cell(0, 7, self.t(f"Date: {self.date}"), new_x="LMARGIN", new_y="NEXT")
        p.multi_cell(0, 7, self.t(overall_line), new_x="LMARGIN", new_y="NEXT")

    def toc_page(self, pages: dict[str, int]) -> None:
        p = self.pdf
        p.add_page()
        self.font(16, True)
        p.cell(0, 10, TOC_TITLE, new_x="LMARGIN", new_y="NEXT")
        self.font(11)
        for num, title in SECTIONS:
            label = self.t(f"{num} {title}")
            p.cell(160, 7, label)
            p.cell(0, 7, str(pages.get(num, "")), align="R", new_x="LMARGIN", new_y="NEXT")

    def body(self, blocks: list[Block]) -> None:
        p = self.pdf
        p.add_page()
        for b in blocks:
            if b.kind == "heading":
                num = _is_section(b.text)
                if num and num != "9.1":
                    if p.get_y() > 240:
                        p.add_page()
                if num:
                    self.section_pages[num] = p.page_no()
                self.font({1: 16, 2: 14, 3: 12}.get(b.level, 11), True)
                p.ln(2)
                p.multi_cell(0, 7, self.t(b.text), new_x="LMARGIN", new_y="NEXT")
            elif b.kind == "para":
                self.font(10)
                p.multi_cell(0, 5.5, self.t(b.text), new_x="LMARGIN", new_y="NEXT")
            elif b.kind == "bullet":
                self.font(10)
                p.multi_cell(0, 5.5, self.t("• " + b.text) if self.unicode else self.t("- " + b.text),
                             new_x="LMARGIN", new_y="NEXT")
            elif b.kind == "table":
                self.font(9)
                p.ln(1)
                with p.table(text_align="LEFT", line_height=5, first_row_as_headings=True) as table:
                    for r in b.rows:
                        row = table.row()
                        for c in r:
                            row.cell(self.t(c))
                p.ln(2)

    def final_page(self, overall_line: str) -> None:
        p = self.pdf
        p.add_page()
        self.font(12, True)
        p.multi_cell(0, 8, self.t("Final certification"), new_x="LMARGIN", new_y="NEXT")
        self.font(12)
        p.multi_cell(0, 8, self.t(overall_line), new_x="LMARGIN", new_y="NEXT")


def _split_final_line(report: str) -> tuple[str, str]:
    body = report_without_score_block(report)
    lines = body.rstrip().splitlines()
    if lines and FINAL_LINE.match(lines[-1].strip()):
        return "\n".join(lines[:-1]), lines[-1].strip()
    return body, ""


def render(report_md: str, out_dir: Path, d: str, slug: str, name: str, date: str, score: dict[str, Any]) -> Path:
    body, _ = _split_final_line(report_md.replace("\ufeff", ""))
    overall_line = f"Overall: {float(score['overall']):.1f} / 100 — {norm_verdict(score['verdict'])}"
    blocks = parse_markdown(body)

    def build(toc_pages: dict[str, int] | None) -> _Renderer:
        r = _Renderer(name, date)
        r.title_page(overall_line)
        if toc_pages is not None:
            r.toc_page(toc_pages)
        r.body(blocks)
        r.final_page(overall_line)
        return r

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        first = build(None)
        if first.pdf.page_no() > 5:
            shifted = {k: v + 1 for k, v in first.section_pages.items()}
            final = build(shifted)
        else:
            final = first
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / report_filename(d, slug, date)
        final.pdf.output(str(out))
    return out


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s.replace("—", "-").replace("–", "-").replace("•", ""))


def _drawable(s: str) -> str:
    """Drop symbols the report font does not encode, such as emoji."""
    return "".join(ch for ch in s if ord(ch) < 0x2500 or ch in "—–")


def verify(path: Path, report_md: str, name: str, score: dict[str, Any]) -> list[str]:
    from pypdf import PdfReader

    problems: list[str] = []
    if not FILENAME_RE.match(path.name):
        problems.append(f"filename {path.name} does not match Overall_Quality_Report_[Deliverable_Name]_[YYYY-MM-DD].pdf")
    if not path.exists():
        return problems + ["PDF missing"]
    pages = [pg.extract_text() or "" for pg in PdfReader(str(path)).pages]
    if _norm(f"Overall Quality Report — {name}") not in _norm(pages[0]):
        problems.append("title page missing 'Overall Quality Report — <Deliverable Name>'")
    has_toc = len(pages) > 1 and TOC_TITLE in pages[1]
    if len(pages) > 5 and not has_toc:
        problems.append("report longer than five pages has no table of contents")
    start = 2 if has_toc else 1
    content = "\n".join(pages[start:])
    pos = []
    for num, title in SECTIONS:
        m = re.search(rf"(?m)^\s*{re.escape(num)}\s+{re.escape(title.split()[0])}", content)
        pos.append(m.start() if m else -1)
    if any(p < 0 for p in pos):
        problems.append(f"sections missing from PDF: {[SECTIONS[i][0] for i, p in enumerate(pos) if p < 0]}")
    elif pos != sorted(pos):
        problems.append("sections out of order in PDF")
    last_lines = [ln.strip() for ln in pages[-1].splitlines() if ln.strip()]
    m = FINAL_LINE.match(last_lines[-1]) if last_lines else None
    if not m:
        problems.append("last line is not 'Overall: xx.x / 100 — Verdict'")
    else:
        if abs(float(m.group(1)) - float(score["overall"])) > 0.05 or \
                _norm(norm_verdict(m.group(2))) != _norm(norm_verdict(score["verdict"])):
            problems.append("final line does not match the JSON score")
    flat = _norm("".join(pages))
    body, _ = _split_final_line(report_md)
    for b in parse_markdown(body):
        if b.kind == "table":
            for r in b.rows:
                for c in r:
                    key = _norm(_drawable(c))
                    if key and key not in flat and _norm(c) not in flat:
                        problems.append(f"table cell truncated or missing: {c[:40]!r}")
                        break
    return problems
