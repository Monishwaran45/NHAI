"""Readers for PDFs and spreadsheets.

PDF: pdfplumber for text, word boxes and tables. Pages with too little text
are treated as scanned and sent to OCR. Spreadsheets: every sheet becomes one "page" holding
one table, with cell coordinates kept as the provenance.
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path
from typing import Optional

from ..config import settings
from .classifier import classify
from .ocr import ocr_page_image
from .types import Cell, IngestedDocument, PageContent, TableContent


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ingest_file(path: str | Path, doc_class: Optional[str] = None, ocr: bool = True) -> IngestedDocument:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        doc = read_pdf(path, ocr=ocr)
    elif suffix in (".xlsx", ".xlsm"):
        doc = read_xlsx(path)
    elif suffix == ".csv":
        doc = read_csv(path)
    elif suffix in (".txt", ".md"):
        text = path.read_text(encoding="utf-8", errors="replace")
        doc = IngestedDocument(path.name, "other", sha256_file(path), [PageContent(page=1, text=text)])
    else:
        raise ValueError(f"Unsupported file type: {suffix}")
    first_text = " ".join(p.text for p in doc.pages[:3])
    doc.doc_class = doc_class or classify(path.name, first_text)
    return doc


# --------------------------------------------------------------------- PDF
def _words_to_lines(words: list[dict]) -> list[tuple[float, str]]:
    lines: dict[int, list[dict]] = {}
    for w in words:
        lines.setdefault(int(round(w["top"] / 3)), []).append(w)
    return [(ws[0]["top"], " ".join(x["text"] for x in sorted(ws, key=lambda x: x["x0"])))
            for _, ws in sorted(lines.items())]


def _caption_above(lines: list[tuple[float, str]], table_top: float) -> Optional[str]:
    above = [t for top, t in lines if top < table_top - 1]
    return above[-1].strip() if above else None


def read_pdf(path: Path, ocr: bool = True) -> IngestedDocument:
    import pdfplumber

    doc = IngestedDocument(path.name, "other", sha256_file(path), [])
    with pdfplumber.open(str(path)) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            words = [{"text": w["text"], "x0": w["x0"], "top": w["top"], "x1": w["x1"], "bottom": w["bottom"]}
                     for w in page.extract_words(keep_blank_chars=False, use_text_flow=True)]
            pc = PageContent(page=idx, text=text, words=words, width=page.width, height=page.height)
            pc.has_text_layer = len(text.strip()) >= settings.min_text_chars_per_page
            if pc.has_text_layer:
                lines = _words_to_lines(words)
                for t_i, tbl in enumerate(page.find_tables(), start=1):
                    rows = []
                    for r in tbl.rows:
                        cells = []
                        for c_bbox in r.cells:
                            if c_bbox is None:
                                cells.append(Cell(""))
                                continue
                            txt = page.within_bbox(c_bbox).extract_text() or ""
                            cells.append(Cell(" ".join(txt.split()), list(c_bbox)))
                        rows.append(cells)
                    if rows and any(c.text for c in rows[0]):
                        pc.tables.append(TableContent(f"p{idx}-t{t_i}", rows, list(tbl.bbox),
                                                      _caption_above(lines, tbl.bbox[1])))
                if pc.tables:
                    boxes = [t.bbox for t in pc.tables]

                    def _outside(obj, boxes=boxes):
                        if "x0" not in obj or "top" not in obj:
                            return True
                        cx, cy = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
                        return not any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3] for b in boxes)

                    pc.narrative_text = page.filter(_outside).extract_text() or ""
            elif ocr and settings.ocr_engine != "none":
                try:
                    scale = 300 / 72
                    img = page.to_image(resolution=300).original
                    pc.text, pc.words, pc.ocr_confidence = ocr_page_image(img, scale)
                    pc.ocr = True
                except Exception as exc:  # OCR failure must not abort ingestion
                    doc.warnings.append(f"OCR failed on page {idx}: {exc}")
            else:
                doc.warnings.append(f"Page {idx} has no text layer and OCR is disabled")
            doc.pages.append(pc)
    return doc


# ------------------------------------------------------------- spreadsheets
def read_xlsx(path: Path) -> IngestedDocument:
    from openpyxl import load_workbook

    wb = load_workbook(str(path), data_only=True, read_only=True)
    doc = IngestedDocument(path.name, "spreadsheet", sha256_file(path), [])
    for idx, ws in enumerate(wb.worksheets, start=1):
        rows: list[list[Cell]] = []
        for r_i, row in enumerate(ws.iter_rows(values_only=True), start=1):
            if row is None or all(v is None or str(v).strip() == "" for v in row):
                continue
            # bbox for spreadsheets: [col_from, row, col_to, row] as cell coordinates
            rows.append([Cell("" if v is None else str(v).strip(), [c_i, r_i, c_i, r_i])
                         for c_i, v in enumerate(row, start=1)])
        text = "\n".join(" | ".join(c.text for c in r) for r in rows)
        doc.pages.append(PageContent(page=idx, text=text, tables=[TableContent(ws.title, rows, caption=ws.title)]))
    wb.close()
    return doc


def read_csv(path: Path) -> IngestedDocument:
    with open(path, newline="", encoding="utf-8-sig") as f:
        raw = [r for r in csv.reader(f) if any(x.strip() for x in r)]
    rows = [[Cell(v.strip(), [c, r, c, r]) for c, v in enumerate(row, start=1)] for r, row in enumerate(raw, start=1)]
    text = "\n".join(" | ".join(c.text for c in r) for r in rows)
    return IngestedDocument(path.name, "spreadsheet", sha256_file(path),
                            [PageContent(page=1, text=text, tables=[TableContent(path.stem, rows, caption=path.stem)])])
