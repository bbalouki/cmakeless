"""Source checkers: file discovery, styles, and turning tool output into findings."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from cmakeless import ToolchainError
from cmakeless.driver.checkers import (
    apply_format,
    check_format,
    format_style_argument,
    project_files,
    render_format_file,
    run_clang_tidy,
    run_codespell,
    run_cppcheck,
)
from cmakeless.driver.sarif import Finding, to_sarif

FakeTool = Callable[[str, str], None]

requires_clang_format = pytest.mark.skipif(
    shutil.which("clang-format") is None, reason="clang-format is not on PATH"
)


def touch(root: Path, *names: str) -> None:
    """Create empty files, parents included."""
    for name in names:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("", encoding="utf-8")


def test_only_the_projects_own_sources_are_checked(tmp_path: Path) -> None:
    """Build trees, vendored code, hidden folders, and exclusions are left out."""
    touch(tmp_path, "src/a.cpp", "include/a.hpp", "src/notes.txt", "legacy/old.cpp", "gen/x.pb.cc")
    touch(tmp_path, "build/b.cpp", "vendor/c.cpp", ".git/d.cpp", "odd-tree/CMakeCache.txt")
    touch(tmp_path, "odd-tree/e.cpp")
    found = project_files(tmp_path, ["legacy/", "*.pb.cc"])
    names = [path.relative_to(tmp_path).as_posix() for path in found]
    assert names == ["include/a.hpp", "src/a.cpp"]


def test_the_style_comes_from_the_name_then_the_file_then_the_default(tmp_path: Path) -> None:
    """A project can override the built-in style in either of two ways."""
    (tmp_path / ".git").mkdir()
    nested = tmp_path / "engine"
    nested.mkdir()
    default = format_style_argument(nested)
    assert json.loads(default.removeprefix("--style="))["BasedOnStyle"] == "Google"
    touch(tmp_path, ".clang-format")
    assert format_style_argument(nested) == "--style=file"
    assert format_style_argument(nested, "google") == "--style=google"


@requires_clang_format
def test_the_scaffolded_file_means_the_same_as_the_built_in_style(tmp_path: Path) -> None:
    """Editors read the file and the checks read the default, so they must agree."""
    source = tmp_path / "a.cpp"
    text = "auto add(int left,int right)->int\n{ int x=1; const long total{left}; return x; }\n"
    source.write_text(text, encoding="utf-8")
    apply_format([source], format_style_argument(tmp_path))
    built_in = source.read_text(encoding="utf-8")
    assert "const long total {left};" in built_in
    source.write_text(text, encoding="utf-8")
    (tmp_path / ".clang-format").write_text(render_format_file(), encoding="utf-8")
    apply_format([source], format_style_argument(tmp_path))
    assert source.read_text(encoding="utf-8") == built_in


@requires_clang_format
def test_formatting_changes_only_the_files_that_need_it(tmp_path: Path) -> None:
    """The check names the file, the fix repairs it, and a second check is clean."""
    good, bad = tmp_path / "good.cpp", tmp_path / "bad.cpp"
    good.write_text("int one;\n", encoding="utf-8")
    bad.write_text("int   two ;\n", encoding="utf-8")
    style = format_style_argument(tmp_path)
    assert {Path(finding.file) for finding in check_format([good, bad], style)} == {bad}
    assert apply_format([good, bad], style) == [bad]
    assert bad.read_text(encoding="utf-8") == "int two;\n"
    assert check_format([good, bad], style) == []


def test_cppcheck_findings_are_parsed_with_their_severity(
    tmp_path: Path, fake_tool: FakeTool
) -> None:
    """Errors stay errors; every softer severity becomes a warning."""
    fake_tool(
        "cppcheck",
        "import sys\n"
        "assert any(a.startswith('--project=') for a in sys.argv)\n"
        "print('src/a.cpp:3:5: error: Array out of bounds [arrayIndexOutOfBounds]',"
        " file=sys.stderr)\n"
        "print('src/a.cpp:9:1: performance: Pass by reference [passedByValue]',"
        " file=sys.stderr)\n",
    )
    findings = run_cppcheck(tmp_path, database=tmp_path / "compile_commands.json")
    assert [(f.line, f.level, f.check, f.tool) for f in findings] == [
        (3, "error", "arrayIndexOutOfBounds", "cppcheck"),
        (9, "warning", "passedByValue", "cppcheck"),
    ]


def test_codespell_findings_carry_the_suggestion(tmp_path: Path, fake_tool: FakeTool) -> None:
    """A non-zero exit with findings is a report, not a failure."""
    fake_tool("codespell", "import sys\nprint(f'{sys.argv[1]}:4: teh ==> the')\nsys.exit(65)\n")
    (finding,) = run_codespell([tmp_path / "a.cpp"])
    assert (finding.file, finding.line) == (str(tmp_path / "a.cpp"), 4)
    assert finding.message == "teh ==> the"


def test_a_tool_that_breaks_is_never_mistaken_for_clean_code(
    tmp_path: Path, fake_tool: FakeTool
) -> None:
    """A failure without findings raises, with the tool's own words."""
    fake_tool("clang-tidy", "import sys\nprint('bad config', file=sys.stderr)\nsys.exit(1)\n")
    with pytest.raises(ToolchainError, match="bad config"):
        run_clang_tidy([tmp_path / "a.cpp"], command=("clang-tidy",), build_dir=tmp_path)


def test_a_header_finding_is_reported_once(tmp_path: Path, fake_tool: FakeTool) -> None:
    """Two sources including one bad header give one finding."""
    fake_tool("clang-tidy", "print('a.hpp:1:2: warning: bad [some-check]')\n")
    sources = [tmp_path / "a.cpp", tmp_path / "b.cpp"]
    findings = run_clang_tidy(sources, command=("clang-tidy",), build_dir=tmp_path)
    assert findings == [Finding("a.hpp", 1, 2, "warning", "bad", "some-check")]


def test_a_missing_checker_says_how_to_install_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The error is the instruction."""
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ToolchainError, match=r"cmakeless\[tools\]"):
        check_format([tmp_path / "a.cpp"], "--style=file")


def test_sarif_gives_each_tool_its_own_run(tmp_path: Path) -> None:
    """Code scanning tracks alerts per tool, so runs must not be merged."""
    findings = [
        Finding(str(tmp_path / "a.cpp"), 1, 1, "warning", "m", "c1"),
        Finding(str(tmp_path / "a.cpp"), 2, 1, "error", "m", "c2", tool="cppcheck"),
    ]
    runs = to_sarif(findings, root=tmp_path, tool_version="1")["runs"]
    names = [run["tool"]["driver"]["name"] for run in runs]
    assert names == ["clang-tidy (via cmakeless)", "cppcheck (via cmakeless)"]
    assert [len(run["results"]) for run in runs] == [1, 1]
    assert len(to_sarif([], root=tmp_path, tool_version="1")["runs"]) == 1
