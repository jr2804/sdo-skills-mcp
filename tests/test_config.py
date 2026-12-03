"""Tests for loading the configuration."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from skillsets_mcp.config import config_paths, get_profile, load_config
from skillsets_mcp.errors import ConfigError
from skillsets_mcp.sources import GitSource, LocalSource

VALID = """
[groups.common]
sources = ["owner/repo/skills/common"]

[groups.tools]
sources = [{ path = "/opt/tools", optional = true }]

[profiles.writer]
title = "Writer"
description = "Writes things."
groups = ["common", "tools"]
skills = ["one"]
"""


def test_config_paths_directory(tmp_path: Path) -> None:
    write(tmp_path / "conf.d" / "b.toml", VALID)
    write(tmp_path / "conf.d" / "a.toml", VALID)
    assert config_paths([tmp_path / "conf.d"]) == [tmp_path / "conf.d" / "a.toml", tmp_path / "conf.d" / "b.toml"]


def test_config_paths_file(tmp_path: Path) -> None:
    path = write(tmp_path / "conf.toml", VALID)
    assert config_paths([path]) == [path]


def test_config_paths_missing(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="does not exist"):
        config_paths([tmp_path / "absent"])


def test_config_paths_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first = write(tmp_path / "one.toml", VALID)
    second = write(tmp_path / "dir" / "two.toml", VALID)
    monkeypatch.setenv("SKILLSETS_CONFIG", os_pathsep_join(first, tmp_path / "dir"))
    assert config_paths() == [first, second]


def test_config_paths_default(fake_home: Path) -> None:
    first = write(fake_home / ".config" / "skillsets-mcp" / "conf.d" / "x.toml", VALID)
    assert config_paths() == [first]


def test_config_paths_empty_default(fake_home: Path) -> None:
    (fake_home / ".config" / "skillsets-mcp" / "conf.d").mkdir(parents=True)
    with pytest.raises(ConfigError, match="no configuration found"):
        config_paths()


def test_load_config(tmp_path: Path) -> None:
    path = write(tmp_path / "conf.toml", VALID)
    config = load_config([path])
    assert set(config.groups) == {"common", "tools"}
    assert config.files == (path,)
    profile = config.profiles["writer"]
    assert profile.title == "Writer"
    assert profile.groups == ("common", "tools")
    assert profile.skills == ("one",)
    common = config.groups["common"].sources[0]
    assert isinstance(common, GitSource)
    assert common.subdir == "skills/common"
    tools = config.groups["tools"].sources[0]
    assert isinstance(tools, LocalSource)
    assert tools.optional is True


def test_duplicate_group(tmp_path: Path) -> None:
    first = write(tmp_path / "a.toml", VALID)
    second = write(tmp_path / "b.toml", "[groups.common]\nsources = ['owner/repo']\n[profiles.x]\ntitle = 'X'\ndescription = 'D.'\ngroups = ['common']\n")
    with pytest.raises(ConfigError, match="group 'common' is defined twice"):
        load_config([first, second])


def test_duplicate_profile(tmp_path: Path) -> None:
    first = write(tmp_path / "a.toml", VALID)
    second = write(
        tmp_path / "b.toml",
        """
[groups.other]
sources = ["owner/repo"]

[profiles.writer]
title = "Writer"
description = "D."
groups = ["other"]
""",
    )
    with pytest.raises(ConfigError, match="profile 'writer' is defined twice"):
        load_config([first, second])


def test_unknown_top_level_key(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "extra = 1\n")
    with pytest.raises(ConfigError, match="unknown key"):
        load_config([path])


def test_groups_not_a_table(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", 'groups = "x"\n')
    with pytest.raises(ConfigError, match=r"\[groups\] must be a table"):
        load_config([path])


def test_group_not_a_table(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "groups = { common = 1 }\n")
    with pytest.raises(ConfigError, match="groups.common must be a table"):
        load_config([path])


def test_unreadable_config(tmp_path: Path) -> None:
    directory = tmp_path / "dir"
    directory.mkdir()
    with pytest.raises(ConfigError, match="cannot read"):
        load_config([directory])


def test_invalid_toml(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "nope = [")
    with pytest.raises(ConfigError, match="a.toml"):
        load_config([path])


def test_group_needs_sources(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "[groups.g]\nsources = []\n")
    with pytest.raises(ConfigError, match="non-empty 'sources'"):
        load_config([path])


def test_group_sources_type(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", '[groups.g]\nsources = "x"\n')
    with pytest.raises(ConfigError, match="non-empty 'sources'"):
        load_config([path])


def test_group_unknown_key(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", '[groups.g]\nsources = ["x"]\notherkey = 1\n')
    with pytest.raises(ConfigError, match="unknown key"):
        load_config([path])


def test_profile_needs_title(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "[profiles.p]\ndescription = 'D.'\ngroups = ['g']\n")
    with pytest.raises(ConfigError, match="'title' must be a non-empty string"):
        load_config([path])


def test_profile_description_empty(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "[profiles.p]\ntitle = 'T'\ndescription = ' '\ngroups = ['g']\n")
    with pytest.raises(ConfigError, match="'description' must be a non-empty string"):
        load_config([path])


def test_profile_groups_missing(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "[profiles.p]\ntitle = 'T'\ndescription = 'D.'\n")
    with pytest.raises(ConfigError, match="'groups' must be a non-empty list"):
        load_config([path])


def test_profile_groups_item_type(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "[profiles.p]\ntitle = 'T'\ndescription = 'D.'\ngroups = [1]\n")
    with pytest.raises(ConfigError, match="must contain non-empty names"):
        load_config([path])


def test_profile_skills_optional(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "[groups.g]\nsources = ['owner/repo']\n[profiles.p]\ntitle = 'T'\ndescription = 'D.'\ngroups = ['g']\n")
    assert load_config([path]).profiles["p"].skills is None


def test_profile_skills_empty(tmp_path: Path) -> None:
    path = write(
        tmp_path / "a.toml",
        "[groups.g]\nsources = ['owner/repo']\n[profiles.p]\ntitle = 'T'\ndescription = 'D.'\ngroups = ['g']\nskills = []\n",
    )
    with pytest.raises(ConfigError, match="'skills' must be a non-empty list"):
        load_config([path])


def test_profile_unknown_group(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "[profiles.p]\ntitle = 'T'\ndescription = 'D.'\ngroups = ['nope']\n")
    with pytest.raises(ConfigError, match="unknown group"):
        load_config([path])


def test_no_profiles(tmp_path: Path) -> None:
    path = write(tmp_path / "a.toml", "[groups.g]\nsources = ['owner/repo']\n")
    with pytest.raises(ConfigError, match="no profiles defined"):
        load_config([path])


def test_get_profile(tmp_path: Path) -> None:
    config = load_config([write(tmp_path / "conf.toml", VALID)])
    assert get_profile(config, "writer").id == "writer"
    with pytest.raises(ConfigError, match="unknown profile 'nope' — available: writer"):
        get_profile(config, "nope")


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def test_example_configuration() -> None:
    config = load_config([Path("examples/conf.d/sdo.toml")])
    assert set(config.profiles) == {"etsi", "3gpp", "itut"}
    assert config.profiles["etsi"].groups == ("common", "etsi", "etsi-tools")
    tools = config.groups["etsi-tools"].sources[0]
    assert isinstance(tools, GitSource)
    assert tools.optional is True


def os_pathsep_join(first: Path, second: Path) -> str:
    return os.pathsep.join((str(first), str(second)))
