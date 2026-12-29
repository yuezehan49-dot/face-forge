"""Keep literal UI strings and formatted status messages in the Chinese catalog."""
import ast
import json
from pathlib import Path
from string import Formatter

import pytest

from modules import gettext

ROOT = Path(__file__).resolve().parents[1]


def test_chinese_catalog_is_complete():
    catalog = json.loads((ROOT / "locales/zh.json").read_text(encoding="utf-8"))
    keys = set()
    for path in [ROOT / "setup_faceforge.py", *(ROOT / "modules").rglob("*.py")]:
        for call in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(call, ast.Call) or not call.args:
                continue
            fn = call.func
            name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", "")
            if name in ("_", "update_status", "set_status"):
                arg = call.args[0]
                assert not isinstance(arg, ast.JoinedStr), (path, call.lineno)
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    keys.add(arg.value)
    assert keys
    assert not keys - catalog.keys()
    for key, translation in catalog.items():
        assert translation.strip() and translation != key, key
        assert fields(key) == fields(translation), key


def fields(template):
    return sorted((name, spec) for _, name, spec, _ in Formatter().parse(template) if name)


@pytest.mark.parametrize("code,expected", [
    ("zh_CN", "zh"), ("zh-Hant-TW", "zh"), ("Chinese (Simplified)_China", "zh"),
    ("fr_FR", "en"), ("en_US", "en"), (None, "en"),
])
def test_locale_detection(monkeypatch, code, expected):
    monkeypatch.setattr(gettext.sys, "platform", "linux")
    monkeypatch.setattr(gettext.locale, "getlocale", lambda: (code, "UTF-8"))
    assert gettext.detect_language() == expected


def test_language_override():
    lang = gettext.LanguageManager("zh")
    assert lang._("Preview") == "预览"
    assert lang.load_language("en")
    assert lang._("Preview") == "Preview"
