"""Where synced git sources live, and the lock file recording their commits."""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from skillsets_mcp.sources import GitSource

CACHE_ENV = "SKILLSETS_CACHE"
LOCK_NAME = "skills.lock.toml"
DEFAULT_CACHE_DIR = Path(".cache") / "skillsets-mcp"


@dataclass(frozen=True)
class LockEntry:
    """One resolved git source."""

    url: str
    ref: str
    commit: str


def resolve_cache(option: Path | None = None) -> Path:
    """The cache root: ``--cache``, ``SKILLSETS_CACHE`` or ``~/.cache/skillsets-mcp``."""
    if option is not None:
        return Path(option).expanduser()
    raw = os.environ.get(CACHE_ENV, "")
    return Path(raw).expanduser() if raw else Path.home() / DEFAULT_CACHE_DIR


def source_dir(cache_root: Path, source: GitSource) -> Path:
    """Where one git source is materialised inside the cache."""
    key = f"{source.url}\n{source.ref or ''}"
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:8]
    host, path = _split_url(source.url)
    slug = "-".join(part for part in (host, *path.removesuffix(".git").split("/")) if part)
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", slug).strip("-.") or "source"
    return cache_root / f"{slug}-{digest}"


def write_lock(cache_root: Path, entries: Mapping[str, LockEntry]) -> Path:
    """Write the resolved commits next to the cache; returns the lock file path."""
    cache_root.mkdir(parents=True, exist_ok=True)
    lines = ["# Written by `skillsets-mcp sync`; do not edit.", "version = 1", ""]
    for locator in sorted(entries):
        entry = entries[locator]
        lines.extend(
            (
                f"[sources.{_key(locator)}]",
                f"url = {json.dumps(entry.url)}",
                f"ref = {json.dumps(entry.ref)}",
                f"commit = {json.dumps(entry.commit)}",
                "",
            )
        )
    path = cache_root / LOCK_NAME
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return path


def _split_url(url: str) -> tuple[str, str]:
    value = url.strip()
    local = value.lower()
    for prefix in ("https://", "http://", "ssh://", "git://", "file://"):
        if local.startswith(prefix):
            value = value[len(prefix) :]
            break
    else:
        if local.startswith("git@"):
            host, _, path = value[len("git@") :].partition(":")
            return host, path
    if "@" in value.split("/", 1)[0]:
        value = value.split("@", 1)[1]
    host, _, path = value.partition("/")
    return host, path


def _key(locator: str) -> str:
    return locator if re.fullmatch(r"[A-Za-z0-9_-]+", locator) else json.dumps(locator)
