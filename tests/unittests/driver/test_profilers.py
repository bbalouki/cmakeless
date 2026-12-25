"""Choosing a runtime profiler and driving it."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from cmakeless import ConfigurationError, ToolchainError
from cmakeless.driver.profilers import record_profile, select_profiler, view_profile

FakeTool = Callable[[str, str], None]

# Writes its own arguments where a real profiler would write samples.
RECORDER = (
    "import sys\n"
    "args = sys.argv[1:]\n"
    "if args[0] == 'record':\n"
    "    open(args[args.index('--output') + 1], 'w').write(' '.join(args))\n"
    "else:\n"
    "    print('VIEW', *args)\n"
)


def test_the_first_installed_profiler_is_chosen(fake_tool: FakeTool) -> None:
    """samply is preferred when present; a name overrides the choice."""
    fake_tool("samply", RECORDER)
    fake_tool("perf", RECORDER)
    assert select_profiler().name == "samply"
    assert select_profiler("perf").name == "perf"


def test_unknown_and_missing_profilers_are_different_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One is a typo, the other needs an install command."""
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ConfigurationError, match="callgrind"):
        select_profiler("gprof")
    with pytest.raises(ToolchainError, match="samply-installer"):
        select_profiler()


def test_a_run_is_recorded_with_its_arguments_and_shown(
    tmp_path: Path, fake_tool: FakeTool, capfd: pytest.CaptureFixture[str]
) -> None:
    """The program and its arguments follow the profiler's own."""
    fake_tool("samply", RECORDER)
    profiler = select_profiler("samply")
    exit_code, recording = record_profile(profiler, Path("app"), ["--size", "3"], tmp_path / "out")
    assert exit_code == 0
    assert recording.read_text(encoding="utf-8").endswith("-- app --size 3")
    view_profile(profiler, recording)
    assert f"VIEW load {recording}" in capfd.readouterr().out


def test_a_profiler_that_records_nothing_is_an_error(tmp_path: Path, fake_tool: FakeTool) -> None:
    """Missing permission must not look like a successful profile."""
    fake_tool("perf", "raise SystemExit(255)\n")
    with pytest.raises(ToolchainError, match="recorded nothing"):
        record_profile(select_profiler("perf"), Path(sys.executable), [], tmp_path)
