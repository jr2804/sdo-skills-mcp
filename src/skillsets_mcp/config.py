"""Load the mise-style configuration hierarchy of groups and one skillset."""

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
CONFIG_NAME = "config.toml"
CONF_D = "conf.d"
PROJECT_DIR = Path(".config") / "skillsets"
GLOBAL_DIR = Path(".config") / "skillsets"
PROJECT_FILES = ("skillsets.local.toml", ".skillsets.toml")


@dataclass(frozen=True)
class Group:
    """A named list of sources; the skills they provide form one set."""

    name: str
    sources: tuple[SkillSource, ...]


@dataclass(frozen=True)
class Skillset:
    """The set of groups one server serves; the closest definition wins."""

    name: str
    title: str
    description: str
    groups: tuple[str, ...] | None
    path: Path


@dataclass(frozen=True)
class Config:
    """Everything loaded from the configuration files."""

    groups: Mapping[str, Group]
    skillsets: tuple[Skillset, ...]
    files: tuple[Path, ...]

    @property
    def skillset(self) -> Skillset:
        """The active skillset: the one from the highest-precedence file."""
        return self.skillsets[0]


def config_paths(
    option: Sequence[Path] | None = None,
    *,
    cwd: Path | None = None,
    home: Path | None = None,
) -> list[Path]:
    """The configuration files: ``--config``, ``SKILLSETS_CONFIG`` or the discovered hierarchy."""
    entries = _entries(option)
    if entries:
        files = _expand(entries)
        if not files:
            where = ", ".join(str(entry) for entry in entries)
            raise ConfigError(f"no configuration found in {where} — expected config.toml or *.toml files")
        return list(dict.fromkeys(files))
    base = cwd or Path.cwd()
    files = discover_config(base, home or Path.home())
    if not files:
        raise ConfigError(
            f"no configuration found — create {PROJECT_FILES[0]} in {base} or {GLOBAL_DIR / CONFIG_NAME} in the home directory",
        )
    return files


def discover_config(cwd: Path, home: Path) -> list[Path]:
    """The project files, then the project config.toml + conf.d, then the global ones."""
    project = cwd / PROJECT_DIR
    global_ = home / GLOBAL_DIR
    candidates = [cwd / name for name in PROJECT_FILES]
    candidates.append(project / CONFIG_NAME)
    candidates.extend(_conf_d(project))
    candidates.append(global_ / CONFIG_NAME)
    candidates.extend(_conf_d(global_))
    return [path for path in candidates if path.is_file()]


def load_config(paths: Sequence[Path]) -> Config:
    """Read every file, merging groups and rejecting duplicate definitions."""
    groups: dict[str, Group] = {}
    group_origin: dict[str, Path] = {}
    skillsets: list[Skillset] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"cannot read {path}: {exc}") from exc
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"{path}: {exc}") from exc
        _no_unknown(data, {"groups", "skillset"}, str(path))
        for name, body in _tables(data, "groups", path).items():
            if name in group_origin:
                raise ConfigError(f"group {name!r} is defined twice: {group_origin[name]} and {path}")
            groups[name] = _group(name, body, path)
            group_origin[name] = path
        if "skillset" in data:
            body = data["skillset"]
            if not isinstance(body, dict):
                raise ConfigError(f"{path}: [skillset] must be a table")
            skillsets.append(_skillset(path.stem, body, path))
    if not skillsets:
        where = ", ".join(str(path) for path in paths)
        raise ConfigError(f"no [skillset] defined in {where}")
    for skillset in skillsets:
        _validate_groups(skillset, groups)
    return Config(groups=groups, skillsets=tuple(skillsets), files=tuple(paths))


def _entries(option: Sequence[Path] | None) -> list[Path]:
    if option:
        return [Path(entry).expanduser() for entry in option]
    raw = os.environ.get(CONFIG_ENV, "")
    return [Path(part).expanduser() for part in raw.split(os.pathsep) if part]


def _expand(entries: Sequence[Path]) -> list[Path]:
    files: list[Path] = []
    for entry in entries:
        if entry.is_dir():
            main = entry / CONFIG_NAME
            if main.is_file():
                files.append(main)
            files.extend(sorted(path for path in entry.glob("*.toml") if path != main))
            files.extend(_conf_d(entry))
        elif entry.is_file():
            files.append(entry)
        else:
            raise ConfigError(f"config path does not exist: {entry}")
    return files


def _conf_d(directory: Path) -> list[Path]:
    conf = directory / CONF_D
    return sorted(conf.glob("*.toml")) if conf.is_dir() else []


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


def _skillset(default_name: str, body: Mapping[str, Any], path: Path) -> Skillset:
    where = f"{path}: [skillset]"
    _no_unknown(body, {"name", "title", "description", "groups"}, where)
    name = _optional_string(body, "name", where) or default_name
    return Skillset(
        name=name,
        title=_optional_string(body, "title", where) or name,
        description=_optional_string(body, "description", where) or "",
        groups=_string_list(body, "groups", where) if "groups" in body else None,
        path=path,
    )


def _validate_groups(skillset: Skillset, groups: Mapping[str, Group]) -> None:
    if skillset.groups is None:
        return
    unknown = [name for name in skillset.groups if name not in groups]
    if unknown:
        known = ", ".join(sorted(groups)) or "none"
        raise ConfigError(f"skillset {skillset.name!r} names unknown group(s) {', '.join(unknown)} — known: {known}")
    for index, name in enumerate(skillset.groups):
        if name in skillset.groups[:index]:
            raise ConfigError(f"skillset {skillset.name!r} names group {name!r} twice")


def _no_unknown(data: Mapping[str, Any], allowed: set[str], where: str) -> None:
    unknown = set(data) - allowed
    if unknown:
        raise ConfigError(f"{where}: unknown key(s): {', '.join(sorted(unknown))} — expected: {', '.join(sorted(allowed))}")


def _optional_string(body: Mapping[str, Any], key: str, where: str) -> str:
    value = body.get(key)
    if value is None:
        return ""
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
