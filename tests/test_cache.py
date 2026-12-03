"""Tests for the cache layout and lock file."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from skillsets_mcp.cache import LockEntry, resolve_cache, source_dir, write_lock
from skillsets_mcp.sources import GitSource


def test_resolve_cache_option(tmp_path: Path) -> None:
    assert resolve_cache(tmp_path / "cache") == tmp_path / "cache"


def test_resolve_cache_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SKILLSETS_CACHE", str(tmp_path / "from-env"))
    assert resolve_cache() == tmp_path / "from-env"


def test_resolve_cache_default(fake_home: Path) -> None:
    assert resolve_cache() == fake_home / ".cache" / "skillsets-mcp"


def test_source_dir_is_stable(tmp_path: Path) -> None:
    source = GitSource(locator="owner/repo/skills/x", url="https://github.com/owner/repo.git", subdir="skills/x")
    first = source_dir(tmp_path, source)
    assert first == source_dir(tmp_path, source)
    assert first.name.startswith("github.com-owner-repo-")
    assert len(first.name.rsplit("-", 1)[1]) == 8


def test_source_dir_ref_changes_the_directory(tmp_path: Path) -> None:
    plain = GitSource(locator="owner/repo", url="https://github.com/owner/repo.git")
    pinned = GitSource(locator="owner/repo@v1", url="https://github.com/owner/repo.git", ref="v1")
    assert source_dir(tmp_path, plain) != source_dir(tmp_path, pinned)


def test_source_dir_scp_and_file_urls(tmp_path: Path) -> None:
    scp = source_dir(tmp_path, GitSource(locator="x", url="git@host:owner/repo.git"))
    assert scp.name.startswith("host-owner-repo-")
    local_file = source_dir(tmp_path, GitSource(locator="y", url="file:///srv/repo"))
    assert local_file.name.startswith("srv-repo-")


def test_write_lock(tmp_path: Path) -> None:
    path = write_lock(
        tmp_path / "cache",
        {
            "owner/repo": LockEntry(url="https://github.com/owner/repo.git", ref="", commit="a" * 40),
            "simple": LockEntry(url="https://example.com/x", ref="v1", commit="b" * 40),
        },
    )
    assert path == tmp_path / "cache" / "skills.lock.toml"
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert data["sources"]["owner/repo"]["commit"] == "a" * 40
    assert data["sources"]["simple"]["ref"] == "v1"
    assert "\r\n" not in path.read_text(encoding="utf-8")


def test_url_with_user_info(tmp_path: Path) -> None:
    source = GitSource(locator="https://user@example.com/group/repo", url="https://user@example.com/group/repo.git")

    assert source_dir(tmp_path, source).name.startswith("example.com-group-repo-")
