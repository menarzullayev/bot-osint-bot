"""Fluent texts (0007.16): every key in uz, ru and en, and every key the code uses exists."""

import re
from pathlib import Path

from fluent.syntax import FluentParser, ast

from osint_bot.i18n import DEFAULT_LANG, SUPPORTED_LANGS, normalize_lang, t

LOCALES = Path(__file__).resolve().parents[2] / "src" / "osint_bot" / "i18n" / "locales"
SOURCE = Path(__file__).resolve().parents[2] / "src" / "osint_bot"


def _keys(lang: str) -> set[str]:
    resource = FluentParser().parse((LOCALES / lang / "bot.ftl").read_text(encoding="utf-8"))
    return {entry.id.name for entry in resource.body if isinstance(entry, ast.Message)}


def test_every_language_has_the_same_keys() -> None:
    reference = _keys(DEFAULT_LANG)
    for lang in SUPPORTED_LANGS:
        assert _keys(lang) == reference, lang


def test_every_key_used_in_code_is_defined() -> None:
    used: set[str] = set()
    for path in SOURCE.rglob("*.py"):
        # Bare calls t("key", ...), also split over lines; attribute or name suffixes excluded.
        source = path.read_text(encoding="utf-8")
        used.update(re.findall(r'(?<![\w.])t\(\s*"([a-z][a-z0-9-]*)"', source))
    assert used
    assert used <= _keys(DEFAULT_LANG)


def test_language_codes_fall_back_to_the_default() -> None:
    assert normalize_lang("ru-RU") == "ru"
    assert normalize_lang("EN") == "en"
    assert normalize_lang("fr") == DEFAULT_LANG  # unsupported language
    assert normalize_lang(None) == DEFAULT_LANG


def test_translation_is_plain_text_without_isolation_marks() -> None:
    value = t("story-removed", "en", label="@x", count=2)
    assert value == "✅ @x removed from the watch list (2 records)."
    assert "\u2068" not in value
    assert "\u2069" not in value
