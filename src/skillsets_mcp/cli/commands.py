"""The skillsets-mcp commands."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from skillsets_mcp.cache import resolve_cache
from skillsets_mcp.catalog import Shadowed, SourceReport, compose, merge_reports, resolve_group, resolve_profile
from skillsets_mcp.cli import args
from skillsets_mcp.config import config_paths, get_profile, load_config
from skillsets_mcp.errors import SkillsetsError
from skillsets_mcp.server import build_server
from skillsets_mcp.sync import sync_sources


def serve(
    *,
    profile: args.Profile,
    config: args.ConfigOption = None,
    cache: args.CacheOption = None,
    transport: args.Transport = "stdio",
    host: args.Host = "127.0.0.1",
    port: args.Port = 8000,
) -> None:
    """Serve one profile over stdio or http."""
    try:
        loaded = load_config(config_paths(config))
        resolution = resolve_profile(loaded, profile, resolve_cache(cache))
    except SkillsetsError as exc:
        raise _fail(exc) from exc
    _report_skipped(resolution.sources)
    mcp = build_server(resolution.profile, resolution.skills)
    print(f"serving {len(resolution.skills)} skills for profile {resolution.profile.id} over {transport}", file=sys.stderr)
    if transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="http", host=host, port=port)


def catalog(
    *,
    profile: args.Profile,
    config: args.ConfigOption = None,
    cache: args.CacheOption = None,
) -> None:
    """List the skills a profile serves."""
    try:
        loaded = load_config(config_paths(config))
        resolution = resolve_profile(loaded, profile, resolve_cache(cache))
    except SkillsetsError as exc:
        raise _fail(exc) from exc
    _report_skipped(resolution.sources)
    print(f"profile {resolution.profile.id} — {len(resolution.skills)} skills")
    for skill in resolution.skills:
        first_line = skill.description.splitlines()[0] if skill.description else "(no description)"
        print(f"  {skill.name:32} {first_line[:96]}")


def check(*, config: args.ConfigOption = None, cache: args.CacheOption = None) -> None:
    """Resolve every group and profile, reporting drift from the configuration."""
    try:
        loaded = load_config(config_paths(config))
        cache_root = resolve_cache(cache)
    except SkillsetsError as exc:
        raise _fail(exc) from exc
    problems: list[str] = []
    print(f"{len(loaded.groups)} group(s), {len(loaded.profiles)} profile(s) from {len(loaded.files)} file(s)")
    reports: dict[str, list[SourceReport]] = {}
    failed: set[str] = set()
    for name in sorted(loaded.groups):
        group = loaded.groups[name]
        try:
            group_reports = resolve_group(group, cache_root)
        except SkillsetsError as exc:
            problems.append(str(exc))
            failed.add(name)
            continue
        reports[name] = group_reports
        merged, shadowed = merge_reports(group_reports)
        print(f"group {name} — {len(merged)} skills from {len(group.sources)} source(s)")
        for report in group_reports:
            if report.skipped is not None:
                print(f"  skipped optional {report.source.locator}: {report.skipped}", file=sys.stderr)
            else:
                print(f"  {report.source.locator}: {len(report.skills)} skills")
        for skill_name in merged:
            print(f"    {skill_name}")
        _report_shadowed(shadowed)
    for name in sorted(loaded.profiles):
        profile = loaded.profiles[name]
        broken = [group for group in profile.groups if group in failed]
        if broken:
            problems.append(f"profile {name!r} cannot be resolved: its group(s) {', '.join(broken)} failed")
            continue
        try:
            skills, shadowed = compose(profile, [report for group in profile.groups for report in reports[group]])
        except SkillsetsError as exc:
            problems.append(str(exc))
            continue
        print(f"profile {name} — {len(skills)} skills")
        _report_shadowed(shadowed)
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        raise SystemExit(1)


def sync(
    *,
    profile: args.OptionalProfile = None,
    config: args.ConfigOption = None,
    cache: args.CacheOption = None,
) -> None:
    """Clone or update the git sources used by the profiles."""
    try:
        loaded = load_config(config_paths(config))
        chosen = [get_profile(loaded, profile)] if profile else [loaded.profiles[name] for name in sorted(loaded.profiles)]
        cache_root = resolve_cache(cache)
    except SkillsetsError as exc:
        raise _fail(exc) from exc
    sources = (source for chosen_profile in chosen for group in chosen_profile.groups for source in loaded.groups[group].sources)
    try:
        result = sync_sources(sources, cache_root)
    except SkillsetsError as exc:
        raise _fail(exc) from exc
    for locator, commit in result.commits.items():
        print(f"synced {locator} at {commit[:12]}")
    for locator, reason in result.skipped:
        print(f"skipped optional {locator}: {reason}", file=sys.stderr)
    if result.lock is not None:
        print(f"lock: {result.lock}")
    elif not result.commits:
        print("nothing to sync — only local sources")


def profiles(*, config: args.ConfigOption = None) -> None:
    """List the profiles."""
    try:
        loaded = load_config(config_paths(config))
    except SkillsetsError as exc:
        raise _fail(exc) from exc
    for profile_id in sorted(loaded.profiles):
        profile = loaded.profiles[profile_id]
        print(f"{profile.id:10} {profile.title:20} {profile.description}")


def _report_skipped(reports: Sequence[SourceReport]) -> None:
    for report in reports:
        if report.skipped is not None:
            print(f"skipped optional {report.source.locator}: {report.skipped}", file=sys.stderr)


def _report_shadowed(shadowed: Sequence[Shadowed]) -> None:
    for shadow in shadowed:
        print(f"  shadowed: {shadow.name} (kept {shadow.kept}, dropped {shadow.dropped})")


def _fail(exc: Exception) -> SystemExit:
    print(f"error: {exc}", file=sys.stderr)
    return SystemExit(1)
