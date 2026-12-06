from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Cell:
    text: str
    bbox: Optional[list[float]] = None


@dataclass
class TableContent:
    table_id: str                       # "p12-t1" for PDFs, "Sheet1" for spreadsheets
    rows: list[list[Cell]]
    bbox: Optional[list[float]] = None
    caption: Optional[str] = None       # nearest text line above the table, if any

    @property
    def header(self) -> list[str]:
        return [c.text for c in self.rows[0]] if self.rows else []


@dataclass
class PageContent:
    page: int                           # 1-based
    text: str = ""
    narrative_text: Optional[str] = None    # page text with table areas removed (None = same as text)
    words: list[dict] = field(default_factory=list)   # {text, x0, top, x1, bottom}
    tables: list[TableContent] = field(default_factory=list)
    has_text_layer: bool = True
    ocr: bool = False
    ocr_confidence: Optional[float] = None
    width: Optional[float] = None
    height: Optional[float] = None


@dataclass
class IngestedDocument:
    filename: str
    doc_class: str
    sha256: str
    pages: list[PageContent]
    warnings: list[str] = field(default_factory=list)

    def report(self) -> dict:
        return {
            "doc_class": self.doc_class,
            "pages": len(self.pages),
            "pages_with_text_layer": sum(p.has_text_layer for p in self.pages),
            "pages_ocr": sum(p.ocr for p in self.pages),
            "tables": sum(len(p.tables) for p in self.pages),
            "warnings": self.warnings,
        }
