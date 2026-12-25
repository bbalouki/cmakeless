"""The tool catalogue: complete entries, install hints, and PATH handling."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from cmakeless.driver.toolbox import (
    COMPILER,
    PLATFORMS,
    TOOLBOX,
    expose_bundled_tools,
    expose_sanitizer_runtime,
    find_llvm_tool,
)
from cmakeless.errors import ToolchainError

FakeTool = Callable[[str, str], None]


@pytest.mark.parametrize("spec", [*TOOLBOX.values(), COMPILER], ids=lambda spec: spec.name)
def test_every_tool_says_what_it_unlocks_and_how_to_install_it(spec: object) -> None:
    """No catalogue entry leaves the user without a next step."""
    assert spec.unlocks  # type: ignore[attr-defined]
    assert spec.install  # type: ignore[attr-defined]
    assert set(spec.install) <= set(PLATFORMS)  # type: ignore[attr-defined]


def test_an_unsupported_platform_is_named_instead_of_a_command() -> None:
    """Valgrind has no Windows build, and the hint admits it."""
    assert "apt install" in TOOLBOX["valgrind"].install_hint("linux")
    assert TOOLBOX["valgrind"].install_hint("windows") == "not available on windows"


def test_bundled_tools_are_found_last(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tools beside the interpreter work, but the user's own PATH wins."""
    monkeypatch.setenv("PATH", "first")
    expose_bundled_tools()
    expose_bundled_tools()
    assert os.environ["PATH"].split(os.pathsep) == ["first", str(Path(sys.executable).parent)]


@pytest.mark.parametrize(
    ("system", "compiler", "expected"),
    [("Windows", "clang++.exe", True), ("Linux", "clang++", False), ("Windows", "cl.exe", False)],
)
def test_clang_on_windows_gets_its_sanitizer_runtime_on_path(
    system: str,
    compiler: str,
    expected: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only the combination that needs the DLL directory has it added."""
    runtime = tmp_path / "lib" / "windows"
    runtime.mkdir(parents=True)
    monkeypatch.setattr(
        "cmakeless.driver.toolbox.subprocess.run",
        lambda command, **_kw: subprocess.CompletedProcess(command, 0, f"{tmp_path}\n", ""),
    )
    monkeypatch.setenv("PATH", "first")
    expose_sanitizer_runtime(system, compiler)
    assert (str(runtime) in os.environ["PATH"]) is expected


def test_llvm_helpers_come_from_the_compiler_that_built_the_project(
    tmp_path: Path, fake_tool: FakeTool
) -> None:
    """A helper beside the compiler wins over another version on PATH."""
    fake_tool("llvm-cov", "")
    on_path = Path(shutil.which("llvm-cov") or "")
    beside = tmp_path / "llvm-18" / "bin"
    beside.mkdir(parents=True)
    helper = beside / on_path.name
    shutil.copy(on_path, helper)
    assert Path(find_llvm_tool("llvm-cov", str(beside / "clang++"))) == helper
    assert Path(find_llvm_tool("llvm-cov", "")) == on_path


def test_a_missing_llvm_helper_is_explained(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The error says where it was looked for, not that a file was not found."""
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ToolchainError, match="neither beside the compiler nor on PATH"):
        find_llvm_tool("llvm-cov", str(tmp_path / "clang++"))
