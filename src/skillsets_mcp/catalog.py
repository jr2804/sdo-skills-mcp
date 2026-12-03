"""Resolve the sources of a profile into the skills it serves."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from fastmcp import Skill

from skillsets_mcp.cache import source_dir
from skillsets_mcp.config import Config, Group, Profile, get_profile
from skillsets_mcp.errors import CatalogError
from skillsets_mcp.sources import GitSource, LocalSource, SkillSource

SKILL_FILE = "SKILL.md"
MAX_DEPTH = 3


@dataclass(frozen=True)
class SourceReport:
    """What one source produced, or why an optional source was skipped."""

    group: str
    source: SkillSource
    root: Path | None
    skills: tuple[Skill, ...] = ()
    skipped: str | None = None


@dataclass(frozen=True)
class Shadowed:
    """A skill a later source provides under a name already taken."""

    name: str
    kept: str
    dropped: str


@dataclass(frozen=True)
class Resolution:
    """A profile's sources and the skills they resolve to."""

    profile: Profile
    sources: tuple[SourceReport, ...]
    skills: tuple[Skill, ...]
    shadowed: tuple[Shadowed, ...]


def resolve_profile(config: Config, profile_id: str, cache_root: Path) -> Resolution:
    """Resolve one profile from the configuration."""
    profile = get_profile(config, profile_id)
    reports: list[SourceReport] = []
    for group_name in profile.groups:
        reports.extend(resolve_group(config.groups[group_name], cache_root))
    skills, shadowed = compose(profile, reports)
    return Resolution(profile=profile, sources=tuple(reports), skills=tuple(skills), shadowed=tuple(shadowed))


def resolve_group(group: Group, cache_root: Path) -> list[SourceReport]:
    """Resolve every source of one group, in declaration order."""
    reports: list[SourceReport] = []
    for source in group.sources:
        root, reason = source_root(source, cache_root)
        if root is None:
            reports.append(SourceReport(group=group.name, source=source, root=None, skipped=reason))
            continue
        try:
            found = discover_skills(root)
        except CatalogError as exc:
            if not source.optional:
                raise
            reports.append(SourceReport(group=group.name, source=source, root=root, skipped=str(exc)))
            continue
        reports.append(SourceReport(group=group.name, source=source, root=root, skills=tuple(found)))
    return reports


def source_root(source: SkillSource, cache_root: Path) -> tuple[Path | None, str | None]:
    """The directory holding a source's skills, or ``(None, reason)`` when an optional one is unavailable."""
    if isinstance(source, LocalSource):
        path = source.path.expanduser()
        if path.is_dir():
            return path, None
        return _unavailable(source, f"does not exist: {path}")
    target = source_dir(cache_root, source)
    if not (target / ".git").is_dir():
        return _unavailable(source, "is not synced — run skillsets-mcp sync")
    root = target / source.subdir if source.subdir else target
    if not root.is_dir():
        return _unavailable(source, f"has no directory {source.subdir!r} in the checkout")
    return root, None


def discover_skills(root: Path) -> list[Skill]:
    """The skills of one source: the root itself, or a container scanned up to three levels."""
    if (root / SKILL_FILE).is_file():
        return [_load(root)]
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        depth = len(Path(dirpath).relative_to(root).parts)
        dirnames[:] = sorted(name for name in dirnames if not name.startswith("."))
        if depth >= MAX_DEPTH:
            dirnames.clear()
        if SKILL_FILE in filenames and depth > 0:
            found.append(Path(dirpath))
            dirnames.clear()
    found.sort(key=lambda path: (len(path.relative_to(root).parts), str(path.relative_to(root)).lower()))
    return [_load(path) for path in found]


def compose(profile: Profile, reports: Sequence[SourceReport]) -> tuple[list[Skill], list[Shadowed]]:
    """Merge the reports and fail loudly when a profile resolves to nothing."""
    merged, shadowed = merge_reports(reports)
    skills = select_skills(profile, merged)
    if not skills:
        hint = " — run skillsets-mcp sync" if any(isinstance(report.source, GitSource) for report in reports) else ""
        raise CatalogError(f"profile {profile.id!r} resolved to 0 skills{hint}")
    return skills, shadowed


def merge_reports(reports: Sequence[SourceReport]) -> tuple[dict[str, Skill], list[Shadowed]]:
    """Merge skills by name; the first report that provides a name wins."""
    merged: dict[str, Skill] = {}
    origins: dict[str, str] = {}
    shadowed: list[Shadowed] = []
    for report in reports:
        for skill in report.skills:
            kept = origins.get(skill.name)
            if kept is not None:
                shadowed.append(Shadowed(name=skill.name, kept=kept, dropped=report.source.locator))
                continue
            merged[skill.name] = skill
            origins[skill.name] = report.source.locator
    return merged, shadowed


def select_skills(profile: Profile, merged: Mapping[str, Skill]) -> list[Skill]:
    """The whole merged set, or the skills listed on the profile."""
    if profile.skills is None:
        return list(merged.values())
    missing = [name for name in profile.skills if name not in merged]
    if missing:
        raise CatalogError(f"profile {profile.id!r} names skills no source provides: {', '.join(missing)}")
    return [merged[name] for name in profile.skills]


def _unavailable(source: SkillSource, reason: str) -> tuple[None, str]:
    if source.optional:
        return None, reason
    raise CatalogError(f"source {source.locator!r} {reason}")


def _load(path: Path) -> Skill:
    try:
        return Skill.from_directory(path)
    except Exception as exc:
        raise CatalogError(f"{path}: {exc}") from exc
