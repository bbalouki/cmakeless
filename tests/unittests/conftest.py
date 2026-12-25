"""Shared fixtures for the unit tests."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

import pytest


@pytest.fixture
def project_dir(tmp_path: Path) -> Path:
    """A minimal on-disk C++ project layout with one real source file."""
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    (source_dir / "main.cpp").write_text("auto main() -> int { return 0; }\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def fake_tool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[str, str], None]:
    """Put stand-in programs, written in Python, first on PATH.

    The stand-in is a real process, so argument passing, exit codes, and
    output streams are exercised exactly as with the tool it replaces.
    """
    directory = tmp_path / "fake-bin"
    directory.mkdir()
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")

    def install(name: str, body: str) -> None:
        """Create one stand-in from its Python source."""
        script = directory / f"{name}_fake.py"
        script.write_text(body, encoding="utf-8")
        if os.name == "nt":
            launcher = directory / f"{name}.cmd"
            launcher.write_text(f'@"{sys.executable}" "{script}" %*\n', encoding="utf-8")
        else:
            launcher = directory / name
            launcher.write_text(
                f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8"
            )
            launcher.chmod(0o755)

    return install
