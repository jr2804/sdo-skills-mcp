"""Tests for package metadata and the console entry point."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError

import pytest

from skillsets_mcp import __about__, __version__
from skillsets_mcp.cli import app as cli_app


def test_version_is_set() -> None:
    assert __version__
    assert True  # a checkout without tags still has a fallback


def test_about() -> None:
    assert __about__.__title__ == "skillsets_mcp"
    assert "skillsets" in __about__.__description__


def test_get_version() -> None:
    assert cli_app._get_version() == __version__


def test_get_version_falls_back_without_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(name: str) -> str:
        raise PackageNotFoundError(name)

    monkeypatch.setattr(cli_app, "version", missing)

    assert cli_app._get_version() == "0.0.0"


def test_main_invokes_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[bool] = []

    def fake_app(*args: object, **kwargs: object) -> None:
        calls.append(True)

    monkeypatch.setattr(cli_app, "app", fake_app)

    cli_app.main()

    assert calls == [True]
