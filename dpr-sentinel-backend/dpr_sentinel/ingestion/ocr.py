"""OCR for scanned pages. Tesseract by default; PaddleOCR if installed and selected.

Returns words with bounding boxes in PDF points so OCR'd values can be
highlighted in the review workbench just like digital text.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Optional

from ..config import settings


def find_tesseract() -> Optional[str]:
    """Return path to the tesseract executable on PATH or standard Windows install locations."""
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in (
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return None


def ocr_page_image(image, scale: float, engine: Optional[str] = None, lang: Optional[str] = None) -> tuple[str, list[dict], float]:
    """OCR a PIL image rendered at ``scale`` (pixels per PDF point).

    Returns (text, words, mean_confidence 0..1).
    """
    engine = (engine or settings.ocr_engine).lower()
    if engine == "paddle":
        try:
            return _paddle(image, scale)
        except ImportError:
            engine = "tesseract"
    if engine == "tesseract":
        return _tesseract(image, scale, lang or settings.ocr_lang)
    return "", [], 0.0


def _tesseract(image, scale: float, lang: str) -> tuple[str, list[dict], float]:
    import pytesseract

    cmd = find_tesseract()
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd

    data = pytesseract.image_to_data(image, lang=lang, output_type=pytesseract.Output.DICT)
    words, confs, lines = [], [], {}
    for i, txt in enumerate(data["text"]):
        txt = (txt or "").strip()
        conf = float(data["conf"][i])
        if not txt or conf < 0:
            continue
        x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
        words.append({"text": txt, "x0": x / scale, "top": y / scale, "x1": (x + w) / scale,
                      "bottom": (y + h) / scale, "conf": conf / 100})
        confs.append(conf / 100)
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(txt)
    text = "\n".join(" ".join(v) for _, v in sorted(lines.items()))
    return text, words, (sum(confs) / len(confs)) if confs else 0.0


def _paddle(image, scale: float) -> tuple[str, list[dict], float]:  # pragma: no cover - optional dependency
    import numpy as np
    from paddleocr import PaddleOCR

    ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    result = ocr.ocr(np.array(image), cls=True) or [[]]
    words, confs, lines = [], [], []
    for box, (txt, conf) in result[0] or []:
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        words.append({"text": txt, "x0": min(xs) / scale, "top": min(ys) / scale,
                      "x1": max(xs) / scale, "bottom": max(ys) / scale, "conf": float(conf)})
        confs.append(float(conf))
        lines.append(txt)
    return "\n".join(lines), words, (sum(confs) / len(confs)) if confs else 0.0
