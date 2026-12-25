"""The git hook and the agent skill installers."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import typer

from cmakeless import ConfigurationError, Quality
from cmakeless._cli.common import app
from cmakeless.cli import main
from cmakeless.tools.hook import install_hook
from cmakeless.tools.skill import install_skill, skill_text
from cmakeless.tools.templates import TEMPLATES

requires_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not on PATH")


@requires_git
def test_the_hook_installs_from_a_subdirectory_and_is_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Running it twice is fine; the hook lands in the repository's own folder."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    nested = tmp_path / "src"
    nested.mkdir()
    monkeypatch.chdir(nested)
    assert main(["hook"]) == 0
    assert main(["hook"]) == 0
    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    assert "cmakeless check --fast" in hook.read_text(encoding="utf-8")


@requires_git
def test_someone_elses_hook_is_never_overwritten(tmp_path: Path) -> None:
    """The error says what to add by hand instead."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\nmake lint\n", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="cmakeless check --fast"):
        install_hook(tmp_path)
    assert "make lint" in hook.read_text(encoding="utf-8")


@requires_git
def test_outside_a_repository_the_hook_explains_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """There is nowhere to install it, so say what to run first."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    with pytest.raises(ConfigurationError, match="git init"):
        install_hook(tmp_path)


def test_the_skill_installs_where_each_convention_looks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The default, a named agent, and any other directory all work."""
    monkeypatch.chdir(tmp_path)
    assert main(["skill"]) == 0
    assert main(["skill", "--agent", "claude"]) == 0
    assert main(["skill", "--directory", "tools/skills"]) == 0
    for parent in (".agents/skills", ".claude/skills", "tools/skills"):
        installed = tmp_path / parent / "cmakeless" / "SKILL.md"
        assert installed.read_text(encoding="utf-8") == skill_text()
    with pytest.raises(ConfigurationError, match="--directory"):
        install_skill(tmp_path, agent="unknown")


def test_the_skill_only_teaches_what_exists() -> None:
    """Every verb, template, and Quality switch it names is real."""
    text = skill_text()
    assert text.startswith("---\nname: cmakeless\n")
    group = typer.main.get_command(app)
    verbs = set(re.findall(r"`cmakeless (\w+)", text))
    assert verbs <= set(group.commands)  # type: ignore[attr-defined]
    assert all(f"`{template}`" in text for template in TEMPLATES)
    table = text.split("## Choose the checks")[1].split("`Quality.strict()`")[0]
    assert {name for name in Quality.__slots__ if f"`{name}=" in table} == set(Quality.__slots__)


def test_every_repository_link_in_the_skill_points_at_a_real_file() -> None:
    """An agent following a link to learn more must not reach a dead end."""
    root = Path(__file__).resolve().parents[3]
    links = re.findall(
        r"https://(?:raw\.githubusercontent|github)\.com/bbalouki/cmakeless/(?:tree/)?main/([^)>\s]+)",
        skill_text(),
    )
    assert links
    assert [link for link in links if not (root / link).exists()] == []
