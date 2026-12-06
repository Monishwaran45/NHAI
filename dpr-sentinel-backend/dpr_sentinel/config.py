"""Runtime settings, read from environment variables (prefix DPR_)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent


def _env(name: str, default: str) -> str:
    return os.environ.get(f"DPR_{name}", default)


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(_env("DATA_DIR", "./data")))
    db_path: str = field(default_factory=lambda: _env("DB_PATH", "./data/dpr_sentinel.sqlite3"))
    rules_dir: Path = field(default_factory=lambda: Path(_env("RULES_DIR", str(PACKAGE_DIR / "rules"))))
    ocr_engine: str = field(default_factory=lambda: _env("OCR_ENGINE", "tesseract"))   # tesseract | paddle | none
    ocr_lang: str = field(default_factory=lambda: _env("OCR_LANG", "eng"))
    min_text_chars_per_page: int = field(default_factory=lambda: int(_env("MIN_TEXT_CHARS", "40")))
    # Local LLM (e.g. Ollama). Disabled unless DPR_LLM_ENABLED=1. Documents never leave the host.
    llm_enabled: bool = field(default_factory=lambda: _env("LLM_ENABLED", "0") == "1")
    llm_endpoint: str = field(default_factory=lambda: _env("LLM_ENDPOINT", "http://127.0.0.1:11434/api/generate"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "qwen2.5:7b-instruct"))
    low_confidence_threshold: float = field(default_factory=lambda: float(_env("LOW_CONFIDENCE", "0.7")))
    api_key: str = field(default_factory=lambda: _env("API_KEY", ""))
    allowed_review_roles: tuple[str, ...] = ("officer", "reviewer", "admin")

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "uploads").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "exports").mkdir(parents=True, exist_ok=True)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
