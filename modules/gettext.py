"""Shared translations for the CLI, Qt windows and processing threads."""

import json
import locale
from pathlib import Path
import sys


def detect_language() -> str:
    """Use the system language even when a macOS shell reports C.UTF-8."""
    try:
        code = locale.getlocale()[0]
    except (ValueError, TypeError):
        code = None
    if sys.platform == "darwin" and code in (None, "C", "POSIX", "en_US"):
        try:
            # Supplied by the AVFoundation camera enumeration dependency.
            from Foundation import NSLocale
            code = NSLocale.preferredLanguages()[0]
        except (ImportError, IndexError, AttributeError):
            pass
    return "zh" if (code or "").lower().startswith(("zh", "chinese")) else "en"


class LanguageManager:
    def __init__(self, default_language="en"):
        self.current_language = "en"
        self.translations = {}
        self.load_language(default_language)

    def load_language(self, language_code: str) -> bool:
        self.current_language = "en"
        self.translations = {}
        if language_code == "en":
            return True
        if not language_code.replace("-", "").isalpha():
            return False
        path = Path(__file__).resolve().parent.parent / "locales" / f"{language_code}.json"
        try:
            self.translations = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print(f"Cannot load language: {language_code}")
            return False
        self.current_language = language_code
        return True

    def _(self, key: str, default=None) -> str:
        return self.translations.get(key, key if default is None else default)


language = LanguageManager()
_ = language._
