"""Property tests for the language normalisation (0008.86: input validation)."""

from hypothesis import given
from hypothesis import strategies as st

from osint_bot.i18n import SUPPORTED_LANGS, normalize_lang


@given(st.one_of(st.none(), st.text()))
def test_normalize_lang_returns_a_supported_language(code: str | None) -> None:
    assert normalize_lang(code) in SUPPORTED_LANGS


@given(st.one_of(st.none(), st.text()))
def test_normalize_lang_is_idempotent(code: str | None) -> None:
    once = normalize_lang(code)
    assert normalize_lang(once) == once
