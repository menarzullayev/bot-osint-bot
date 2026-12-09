"""fluent.runtime 0.4.0 turns an argument longer than 2500 characters into `{???}`.

The limit is lifted where the bundles are built (osint_bot.i18n). This test fails without it.
"""

from osint_bot.i18n import t


def test_six_thousand_character_argument_renders_complete() -> None:
    value = "ab" * 3000  # 6000 characters, above the library's 2500 default
    text = t("bot-start-greeting", "uz", name=value)
    assert value in text
    assert "{???}" not in text
