"""Tests for resolving sources into skills."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from skillsets_mcp.cache import source_dir
from skillsets_mcp.catalog import (
    SourceReport,
    compose,
    discover_skills,
    merge_reports,
    resolve_group,
    resolve_profile,
    select_skills,
    source_root,
)
from skillsets_mcp.config import Config, Group, Profile
from skillsets_mcp.errors import CatalogError
from skillsets_mcp.sources import GitSource, LocalSource

WRITE = Callable[..., Path]


def test_discover_a_single_skill_root(make_skill: WRITE) -> None:
    root = make_skill("solo")
    assert [skill.name for skill in discover_skills(root)] == ["solo"]


def test_discover_a_container(tmp_path: Path, make_skill: WRITE) -> None:
    make_skill("root/a")
    make_skill("root/z/deep")
    assert [skill.name for skill in discover_skills(tmp_path / "root")] == ["a", "deep"]


def test_discover_stops_at_three_levels(tmp_path: Path, make_skill: WRITE) -> None:
    make_skill("root/a/b/c/d")
    assert discover_skills(tmp_path / "root") == []


def test_discover_skips_dot_directories(tmp_path: Path, make_skill: WRITE) -> None:
    make_skill("root/.hidden/x")
    assert discover_skills(tmp_path / "root") == []


def test_discover_shadowing_stops_at_the_first_skill(tmp_path: Path, make_skill: WRITE) -> None:
    make_skill("root/a")
    make_skill("root/a/b")
    assert [skill.name for skill in discover_skills(tmp_path / "root")] == ["a"]


def test_discover_rejects_an_invalid_skill(tmp_path: Path) -> None:
    folder = tmp_path / "bad"
    folder.mkdir()
    (folder / "SKILL.md").write_text("---\nname: other\ndescription: D.\n---\n", encoding="utf-8", newline="\n")
    with pytest.raises(CatalogError, match="bad"):
        discover_skills(tmp_path)


def test_source_root_local(make_skill: WRITE) -> None:
    root = make_skill("solo")
    assert source_root(local(root), Path("cache")) == (root, None)


def test_source_root_local_missing(tmp_path: Path) -> None:
    missing = tmp_path / "absent"
    with pytest.raises(CatalogError, match="does not exist"):
        source_root(local(missing), tmp_path)
    assert source_root(local(missing, optional=True), tmp_path) == (None, f"does not exist: {missing}")


def test_source_root_git_not_synced(tmp_path: Path) -> None:
    with pytest.raises(CatalogError, match="is not synced — run skillsets-mcp sync"):
        source_root(git(), tmp_path)
    assert source_root(git(optional=True), tmp_path) == (None, "is not synced — run skillsets-mcp sync")


def test_source_root_git_synced(tmp_path: Path) -> None:
    source = git()
    target = source_dir(tmp_path, source)
    (target / ".git").mkdir(parents=True)
    assert source_root(source, tmp_path) == (target, None)


def test_source_root_git_subdir(tmp_path: Path) -> None:
    source = git(subdir="skills/x")
    target = source_dir(tmp_path, source)
    (target / ".git").mkdir(parents=True)
    with pytest.raises(CatalogError, match="has no directory 'skills/x'"):
        source_root(source, tmp_path)
    assert source_root(git(subdir="skills/x", optional=True), tmp_path) == (None, "has no directory 'skills/x' in the checkout")
    (target / "skills" / "x").mkdir(parents=True)
    assert source_root(source, tmp_path) == (target / "skills" / "x", None)


def test_resolve_group_skips_an_optional_failure(tmp_path: Path) -> None:
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "SKILL.md").write_text("---\nname: other\ndescription: D.\n---\n", encoding="utf-8", newline="\n")
    group = Group(name="g", sources=(local(broken, optional=True), local(tmp_path / "absent", optional=True)))
    reports = resolve_group(group, tmp_path)
    assert [report.skipped is not None for report in reports] == [True, True]
    assert reports[0].root == broken
    strict = Group(name="g", sources=(local(broken),))
    with pytest.raises(CatalogError, match="broken"):
        resolve_group(strict, tmp_path)


def test_merge_reports_first_wins(make_skill: WRITE) -> None:
    first = make_skill("one/same")
    second = make_skill("two/same")
    reports = [
        SourceReport(group="g", source=local(first.parent, locator="first"), root=first.parent, skills=tuple(discover_skills(first.parent))),
        SourceReport(group="g", source=local(second.parent, locator="second"), root=second.parent, skills=tuple(discover_skills(second.parent))),
    ]
    merged, shadowed = merge_reports(reports)
    assert list(merged) == ["same"]
    assert [(item.name, item.kept, item.dropped) for item in shadowed] == [("same", "first", "second")]


def test_select_skills(make_skill: WRITE) -> None:
    root = make_skill("solo")
    merged = {skill.name: skill for skill in discover_skills(root)}
    profile = Profile(id="p", title="T", description="D.", groups=("g",))
    assert [skill.name for skill in select_skills(profile, merged)] == ["solo"]
    filtered = Profile(id="p", title="T", description="D.", groups=("g",), skills=("solo",))
    assert [skill.name for skill in select_skills(filtered, merged)] == ["solo"]
    missing = Profile(id="p", title="T", description="D.", groups=("g",), skills=("nope",))
    with pytest.raises(CatalogError, match="names skills no source provides: nope"):
        select_skills(missing, merged)


def test_compose_empty_set(make_skill: WRITE) -> None:
    profile = Profile(id="p", title="T", description="D.", groups=("g",))
    empty_local = SourceReport(group="g", source=local(make_skill("solo")), root=make_skill("solo"))
    with pytest.raises(CatalogError, match="resolved to 0 skills$"):
        compose(profile, [empty_local])
    empty_git = SourceReport(group="g", source=git(), root=None, skipped="is not synced")
    with pytest.raises(CatalogError, match="run skillsets-mcp sync"):
        compose(profile, [empty_git])


def git(*, subdir: str | None = None, optional: bool = False) -> GitSource:
    return GitSource(locator="owner/repo", url="https://github.com/owner/repo.git", subdir=subdir, optional=optional)


def test_resolve_profile(make_skill: WRITE) -> None:
    root = make_skill("root/a")
    loaded = config([Group(name="g", sources=(local(root.parent),))])
    resolution = resolve_profile(loaded, "p", make_skill("cache"))
    assert [skill.name for skill in resolution.skills] == ["a"]
    assert resolution.profile.id == "p"
    assert resolution.shadowed == ()


def test_resolve_profile_shadowed(make_skill: WRITE) -> None:
    first = make_skill("one/dupe")
    second = make_skill("two/dupe")
    loaded = config(
        [
            Group(name="g1", sources=(local(first.parent, locator="first"),)),
            Group(name="g2", sources=(local(second.parent, locator="second"),)),
        ]
    )
    resolution = resolve_profile(loaded, "p", make_skill("cache"))
    assert [(item.name, item.kept, item.dropped) for item in resolution.shadowed] == [("dupe", "first", "second")]


def local(root: Path, *, optional: bool = False, locator: str | None = None) -> LocalSource:
    return LocalSource(locator=locator or str(root), path=root, optional=optional)


def config(groups: list[Group], *, skills: tuple[str, ...] | None = None) -> Config:
    profile = Profile(id="p", title="T", description="D.", groups=tuple(group.name for group in groups), skills=skills)
    return Config(groups={group.name: group for group in groups}, profiles={"p": profile}, files=(Path("conf.toml"),))
