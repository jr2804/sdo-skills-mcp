"""Load the configuration: the files in conf.d that define groups and profiles."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from skillsets_mcp.errors import ConfigError
from skillsets_mcp.sources import SkillSource, parse_source

CONFIG_ENV = "SKILLSETS_CONFIG"
DEFAULT_CONFIG_DIR = Path(".config") / "skillsets-mcp" / "conf.d"


@dataclass(frozen=True)
class Group:
    """A named list of sources; the skills they provide form one set."""

    name: str
    sources: tuple[SkillSource, ...]


@dataclass(frozen=True)
class Profile:
    """A named composition of groups, served as one MCP server."""

    id: str
    title: str
    description: str
    groups: tuple[str, ...]
    skills: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Config:
    """Everything loaded from the configuration files."""

    groups: Mapping[str, Group]
    profiles: Mapping[str, Profile]
    files: tuple[Path, ...]


def config_paths(option: Sequence[Path] | None = None) -> list[Path]:
    """The configuration files: ``--config``, ``SKILLSETS_CONFIG`` or the default conf.d."""
    if option:
        entries = [Path(entry).expanduser() for entry in option]
    else:
        raw = os.environ.get(CONFIG_ENV, "")
        entries = [Path(part).expanduser() for part in raw.split(os.pathsep) if part]
        if not entries:
            entries = [Path.home() / DEFAULT_CONFIG_DIR]
    files: list[Path] = []
    for entry in entries:
        if entry.is_dir():
            files.extend(sorted(entry.glob("*.toml")))
        elif entry.is_file():
            files.append(entry)
        else:
            raise ConfigError(f"config path does not exist: {entry}")
    unique = list(dict.fromkeys(files))
    if not unique:
        where = ", ".join(str(entry) for entry in entries)
        raise ConfigError(f"no configuration found in {where} — create a *.toml file with [groups.<name>] and [profiles.<name>] tables")
    return unique


def load_config(paths: Sequence[Path]) -> Config:
    """Read every file, merging groups and profiles and rejecting duplicates."""
    groups: dict[str, Group] = {}
    profiles: dict[str, Profile] = {}
    origin: dict[tuple[str, str], Path] = {}
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"cannot read {path}: {exc}") from exc
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"{path}: {exc}") from exc
        _no_unknown(data, {"groups", "profiles"}, str(path))
        for name, body in _tables(data, "groups", path).items():
            if (name, "group") in origin:
                raise ConfigError(f"group {name!r} is defined twice: {origin[(name, 'group')]} and {path}")
            groups[name] = _group(name, body, path)
            origin[(name, "group")] = path
        for name, body in _tables(data, "profiles", path).items():
            if (name, "profile") in origin:
                raise ConfigError(f"profile {name!r} is defined twice: {origin[(name, 'profile')]} and {path}")
            profiles[name] = _profile(name, body, path)
            origin[(name, "profile")] = path
    if not profiles:
        where = ", ".join(str(path) for path in paths)
        raise ConfigError(f"no profiles defined in {where}")
    for profile in profiles.values():
        unknown = [name for name in profile.groups if name not in groups]
        if unknown:
            known = ", ".join(sorted(groups)) or "none"
            raise ConfigError(f"profile {profile.id!r} names unknown group(s) {', '.join(unknown)} — known: {known}")
    return Config(groups=groups, profiles=profiles, files=tuple(paths))


def get_profile(config: Config, profile_id: str) -> Profile:
    """One profile by id, or an error naming the available ids."""
    profile = config.profiles.get(profile_id)
    if profile is None:
        known = ", ".join(sorted(config.profiles)) or "none"
        raise ConfigError(f"unknown profile {profile_id!r} — available: {known}")
    return profile


def _tables(data: Mapping[str, Any], key: str, path: Path) -> Mapping[str, Any]:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise ConfigError(f"{path}: [{key}] must be a table")
    for name, body in value.items():
        if not isinstance(body, dict):
            raise ConfigError(f"{path}: {key}.{name} must be a table")
    return value


def _group(name: str, body: Mapping[str, Any], path: Path) -> Group:
    where = f"{path}: group {name!r}"
    _no_unknown(body, {"sources"}, where)
    raw = body.get("sources")
    if not isinstance(raw, list) or not raw:
        raise ConfigError(f"{where}: needs a non-empty 'sources' list")
    sources = tuple(parse_source(item, where=where) for item in raw)
    return Group(name=name, sources=sources)


def _profile(name: str, body: Mapping[str, Any], path: Path) -> Profile:
    where = f"{path}: profile {name!r}"
    _no_unknown(body, {"title", "description", "groups", "skills"}, where)
    return Profile(
        id=name,
        title=_string(body, "title", where),
        description=_string(body, "description", where),
        groups=_string_list(body, "groups", where),
        skills=_string_list(body, "skills", where) if "skills" in body else None,
    )


def _no_unknown(data: Mapping[str, Any], allowed: set[str], where: str) -> None:
    unknown = set(data) - allowed
    if unknown:
        raise ConfigError(f"{where}: unknown key(s): {', '.join(sorted(unknown))} — expected: {', '.join(sorted(allowed))}")


def _string(body: Mapping[str, Any], key: str, where: str) -> str:
    value = body.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where}: '{key}' must be a non-empty string")
    return value


def _string_list(body: Mapping[str, Any], key: str, where: str) -> tuple[str, ...]:
    value = body.get(key)
    if not isinstance(value, list) or not value:
        raise ConfigError(f"{where}: '{key}' must be a non-empty list of names")
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ConfigError(f"{where}: '{key}' must contain non-empty names")
    return tuple(value)
