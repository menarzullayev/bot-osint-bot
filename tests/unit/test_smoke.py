"""Smoke test: the package imports and exposes its docstring."""

import osint_bot


def test_package_imports() -> None:
    assert osint_bot.__doc__ is not None
