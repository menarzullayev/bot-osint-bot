"""User-facing texts in Fluent (0007.16): `locales/{uz,ru,en}/bot.ftl`, default uz, then ru, en."""

from functools import cache
from pathlib import Path

from fluent.runtime import FluentLocalization, FluentResourceLoader, resolver

SUPPORTED_LANGS: tuple[str, ...] = ("uz", "ru", "en")
DEFAULT_LANG = "uz"
RESOURCE_IDS = ["bot.ftl"]
# fluent.runtime 0.4.0 caps an argument at 2500 characters; longer ones render as {???}.
resolver.MAX_PART_LENGTH = 1_000_000
_LOADER = FluentResourceLoader(str(Path(__file__).parent / "locales" / "{locale}"))


def normalize_lang(code: str | None) -> str:
    """Telegram `language_code` (for example `ru-RU`) to a supported language, else the default."""
    if not code:
        return DEFAULT_LANG
    base = code.lower().split("-")[0]
    return base if base in SUPPORTED_LANGS else DEFAULT_LANG


@cache
def _localization(lang: str) -> FluentLocalization:
    chain = [lang, *(item for item in SUPPORTED_LANGS if item != lang)]
    # Isolation marks off: the texts are sent to Telegram as plain text.
    return FluentLocalization(chain, RESOURCE_IDS, _LOADER, use_isolating=False)


def t(key: str, lang: str = DEFAULT_LANG, /, **args: object) -> str:
    """Format message `key` for `lang`; a missing translation falls back along the chain."""
    return _localization(normalize_lang(lang)).format_value(key, args)
