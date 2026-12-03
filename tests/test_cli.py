"""The command line: serve, profiles, catalog, check and sync."""

from __future__ import annotations

import runpy
from pathlib import Path
from typing import Any

import pytest

from skillsets_mcp.cli import app as cli_app
from skillsets_mcp.cli import commands
from skillsets_mcp.config import CONFIG_ENV
from skillsets_mcp.errors import SyncError
from skillsets_mcp.sync import SyncResult


def test_profiles_lists_every_profile(make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    text = f"""
[groups.all]
sources = ["{skills_root.as_posix()}"]

[profiles.beta]
title = "Beta Writer"
description = "Second."
groups = ["all"]

[profiles.alpha]
title = "Alpha Writer"
description = "First."
groups = ["all"]
"""
    path = make_config(text)

    run(["profiles", "--config", str(path)])

    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in lines] == ["alpha", "beta"]
    assert "Alpha Writer" in lines[0]


def test_profiles_reports_a_missing_configuration(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_fail(["profiles", "--config", str(tmp_path / "absent.toml")])

    assert "error: config path does not exist" in capsys.readouterr().err


def test_config_from_environment(monkeypatch: pytest.MonkeyPatch, make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv(CONFIG_ENV, str(make_config(config_text(skills_root))))

    run(["profiles"])

    assert "Test Writer" in capsys.readouterr().out


def test_catalog_lists_the_served_skills(make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(["catalog", "--profile", "test", "--config", str(make_config(config_text(skills_root)))])

    out = capsys.readouterr().out
    assert "profile test — 3 skills" in out
    assert "sdo-common" in out
    assert "etsi-only" in out


def test_catalog_skips_optional_sources(make_config: Any, skills_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    missing = (tmp_path / "absent").as_posix()
    text = f"""
[groups.all]
sources = ["{skills_root.as_posix()}", {{ path = "{missing}", optional = true }}]

[profiles.test]
title = "Test Writer"
description = "A test profile."
groups = ["all"]
"""

    run(["catalog", "--profile", "test", "--config", str(make_config(text))])

    assert f"skipped optional {missing}: does not exist" in capsys.readouterr().err


def test_catalog_reports_a_bad_profile(make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_fail(["catalog", "--profile", "nope", "--config", str(make_config(config_text(skills_root)))])

    assert "unknown profile 'nope'" in capsys.readouterr().err


def test_check_reports_groups_and_profiles(make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(["check", "--config", str(make_config(config_text(skills_root)))])

    out = capsys.readouterr().out
    assert "1 group(s), 1 profile(s) from 1 file(s)" in out
    assert "group all — 3 skills from 1 source(s)" in out
    assert "    sdo-common" in out
    assert "profile test — 3 skills" in out


def test_check_reports_problems(make_config: Any, capsys: pytest.CaptureFixture[str]) -> None:
    text = """
[groups.g]
sources = ["owner/repo"]

[profiles.test]
title = "Test Writer"
description = "A test profile."
groups = ["g"]
"""

    run_fail(["check", "--config", str(make_config(text))])

    err = capsys.readouterr().err
    assert "error: source 'owner/repo' is not synced — run skillsets-mcp sync" in err
    assert "error: profile 'test' cannot be resolved: its group(s) g failed" in err


def test_check_reports_shadowed_skills(make_config: Any, make_skill: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    first = make_skill("one/sdo-common").parent
    second = make_skill("two/sdo-common").parent
    text = f"""
[groups.all]
sources = ["{first.as_posix()}", "{second.as_posix()}"]

[profiles.test]
title = "Test Writer"
description = "A test profile."
groups = ["all"]
"""

    run(["check", "--config", str(make_config(text))])

    out = capsys.readouterr().out
    assert f"shadowed: sdo-common (kept {first.as_posix()}, dropped {second.as_posix()})" in out
    assert "group all — 1 skills from 2 source(s)" in out


def test_check_reports_a_missing_configuration(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_fail(["check", "--config", str(tmp_path / "absent.toml")])

    assert "error: config path does not exist" in capsys.readouterr().err


def test_check_reports_optional_skips_and_filtered_skills(make_config: Any, skills_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    missing = (tmp_path / "absent").as_posix()
    text = f"""
[groups.all]
sources = ["{skills_root.as_posix()}", {{ path = "{missing}", optional = true }}]

[profiles.test]
title = "Test Writer"
description = "A test profile."
groups = ["all"]
skills = ["nope"]
"""

    run_fail(["check", "--config", str(make_config(text))])

    err = capsys.readouterr().err
    assert f"skipped optional {missing}: does not exist" in err
    assert "error: profile 'test' names skills no source provides: nope" in err


def test_serve_runs_the_stdio_transport(make_config: Any, skills_root: Path, stub: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    run(["serve", "--profile", "test", "--config", str(make_config(config_text(skills_root)))])

    assert stub == {"transport": "stdio"}
    assert "serving 3 skills for profile test over stdio" in capsys.readouterr().err


def test_serve_runs_the_http_transport(make_config: Any, skills_root: Path, stub: dict[str, Any]) -> None:
    run(["serve", "--profile", "test", "--config", str(make_config(config_text(skills_root))), "--transport", "http", "--port", "9001"])

    assert stub == {"transport": "http", "host": "127.0.0.1", "port": 9001}


def test_serve_reports_a_bad_profile(make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_fail(["serve", "--profile", "nope", "--config", str(make_config(config_text(skills_root)))])

    assert "unknown profile 'nope'" in capsys.readouterr().err


def test_sync_with_only_local_sources(make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(["sync", "--config", str(make_config(config_text(skills_root)))])

    assert "nothing to sync — only local sources" in capsys.readouterr().out


def test_sync_reports_commits_lock_and_skips(monkeypatch: pytest.MonkeyPatch, make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    seen: list[str] = []

    def fake_sync(sources: Any, cache_root: Path) -> SyncResult:
        seen.extend(source.locator for source in sources)
        return SyncResult(commits={"owner/repo": "abcdef1234567890"}, skipped=(("opt/repo", "is not synced"),), lock=cache_root / "skills.lock.toml")

    monkeypatch.setattr(commands, "sync_sources", fake_sync)

    run(["sync", "--config", str(make_config(config_text(skills_root)))])

    captured = capsys.readouterr()
    assert seen == [skills_root.as_posix()]
    assert "synced owner/repo at abcdef123456" in captured.out
    assert "lock:" in captured.out
    assert "skipped optional opt/repo: is not synced" in captured.err


def test_sync_reports_errors(monkeypatch: pytest.MonkeyPatch, make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def fake_sync(sources: Any, cache_root: Path) -> SyncResult:
        raise SyncError("git is not installed or not on PATH")

    monkeypatch.setattr(commands, "sync_sources", fake_sync)

    run_fail(["sync", "--config", str(make_config(config_text(skills_root)))])

    assert "error: git is not installed or not on PATH" in capsys.readouterr().err


def test_sync_reports_a_bad_profile(make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run_fail(["sync", "--profile", "nope", "--config", str(make_config(config_text(skills_root)))])

    assert "unknown profile 'nope'" in capsys.readouterr().err


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    run(["--version"])

    assert capsys.readouterr().out.strip()


@pytest.mark.filterwarnings("ignore:Cyclopts application invoked without tokens")
def test_main_runs_the_app(monkeypatch: pytest.MonkeyPatch, make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = make_config(config_text(skills_root))
    monkeypatch.setattr("sys.argv", ["skillsets-mcp", "profiles", "--config", str(path)])

    with pytest.raises(SystemExit) as exit_info:
        cli_app.main()

    assert exit_info.value.code == 0
    assert "Test Writer" in capsys.readouterr().out


@pytest.mark.filterwarnings("ignore:Cyclopts application invoked without tokens")
def test_module_runs_as_main(monkeypatch: pytest.MonkeyPatch, make_config: Any, skills_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = make_config(config_text(skills_root))
    monkeypatch.setattr("sys.argv", ["skillsets-mcp", "profiles", "--config", str(path)])

    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("skillsets_mcp", run_name="__main__")

    assert exit_info.value.code == 0
    assert "Test Writer" in capsys.readouterr().out


def config_text(skills_root: Path, *, extra: str = "", profile: str = "test") -> str:
    return f"""
[groups.all]
sources = ["{skills_root.as_posix()}"]

[profiles.{profile}]
title = "Test Writer"
description = "A test profile."
groups = ["all"]
{extra}
"""


@pytest.fixture
def stub(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Replace the server with one that records how it was run."""
    recorded: dict[str, Any] = {}

    class Stub:
        @staticmethod
        def run(**kwargs: Any) -> None:
            recorded.update(kwargs)

    monkeypatch.setattr(commands, "build_server", lambda profile, skills: Stub())
    return recorded


def run(tokens: list[str]) -> None:
    """Run the CLI in-process. Cyclopts exits the process when a command returns."""
    with pytest.raises(SystemExit) as exit_info:
        cli_app.app(tokens)

    assert exit_info.value.code == 0


def run_fail(tokens: list[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli_app.app(tokens)

    assert exit_info.value.code == 1
