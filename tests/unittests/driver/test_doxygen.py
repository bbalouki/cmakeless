"""The generated Doxyfile, and real documentation when Doxygen is installed."""

from __future__ import annotations

import dataclasses
import shutil
from pathlib import Path

import pytest

from cmakeless import ToolchainError
from cmakeless.driver.doxygen import DoxygenJob, parse_doxygen, render_doxyfile, run_doxygen

requires_doxygen = pytest.mark.skipif(
    shutil.which("doxygen") is None, reason="doxygen is not on PATH"
)

HEADER = """\
#pragma once

/// Adds two integers.
/// @param wrong There is no such parameter.
auto add(int left, int right) -> int;
"""


@pytest.fixture
def job(tmp_path: Path) -> DoxygenJob:
    """A one-header project to document."""
    header = tmp_path / "my project" / "add.hpp"
    header.parent.mkdir()
    header.write_text(HEADER, encoding="utf-8")
    return DoxygenJob("demo", "1.0", header.parent, tmp_path / "docs", (header,))


def test_later_settings_override_earlier_ones(job: DoxygenJob) -> None:
    """Defaults, then the project's Doxyfile, then what project.docs() set."""
    (job.root / "Doxyfile").write_text("QUIET = NO\n", encoding="utf-8")
    text = render_doxyfile(
        dataclasses.replace(job, settings={"HTML_COLORSTYLE": "DARK"}), diagrams=False
    )
    order = [text.index(part) for part in ("PROJECT_NAME", "@INCLUDE", "OUTPUT_DIRECTORY")]
    assert order == sorted(order)
    assert text.rstrip().endswith("HTML_COLORSTYLE = DARK")
    assert "HAVE_DOT = NO" in text


def test_requiring_documentation_stops_extracting_everything(job: DoxygenJob) -> None:
    """EXTRACT_ALL hides undocumented-code warnings, so the two exclude each other."""
    assert "EXTRACT_ALL = YES" in render_doxyfile(job, diagrams=True)
    strict = dataclasses.replace(job, require_documentation=True)
    assert "EXTRACT_ALL = NO" in render_doxyfile(strict, diagrams=True)


def test_windows_paths_in_warnings_are_parsed() -> None:
    """A drive letter's colon is not the line separator."""
    (finding,) = parse_doxygen("C:/a b/x.hpp:12: warning: not documented.\n")
    assert (finding.file, finding.line, finding.tool) == ("C:/a b/x.hpp", 12, "doxygen")


@requires_doxygen
def test_real_doxygen_writes_html_and_reports_a_wrong_parameter(job: DoxygenJob) -> None:
    """A path with a space works, and the bad @param is found."""
    front_page, findings = run_doxygen(job)
    assert front_page.is_file()
    assert any("wrong" in finding.message for finding in findings)


def test_missing_doxygen_says_how_to_install_it(
    job: DoxygenJob, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The error is the instruction."""
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ToolchainError, match="Install it with"):
        run_doxygen(job)
