"""The cmake_snapshot fixture, exercised through a real inner pytest run."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from cmakeless import BUILD_SCRIPT_NAME
from cmakeless_pytest import DESCRIPTION_NAME, nearest_description

pytest_plugins = ["pytester"]

DESCRIPTION = """\
from cmakeless import Project

project = Project("demo", cpp_std=20)
project.add_executable("demo", sources=["src/main.cpp"])
project.build()
"""

SNAPSHOT_TEST = """\
def test_cmake(cmake_snapshot):
    cmake_snapshot()
"""


@pytest.fixture
def project(pytester: pytest.Pytester) -> pytest.Pytester:
    """An inner project with a description and one snapshot test under tests/."""
    pytester.mkdir("src")
    (pytester.path / "src" / "main.cpp").write_text("auto main() -> int { return 0; }\n")
    pytester.makefile(".py", cmakelessfile=DESCRIPTION)
    pytester.mkdir("tests")
    (pytester.path / "tests" / "test_build.py").write_text(SNAPSHOT_TEST)
    return pytester


def test_the_first_run_fails_until_a_snapshot_is_recorded(project: pytest.Pytester) -> None:
    """No snapshot means a failure naming the option, then recording passes."""
    first = project.runpytest("tests")
    first.assert_outcomes(failed=1)
    first.stdout.fnmatch_lines(["*--update-cmake-snapshots*"])
    project.runpytest("tests", "--update-cmake-snapshots").assert_outcomes(passed=1)
    recorded = project.path / "tests" / "snapshots" / "test_cmake" / "CMakeLists.txt.snapshot"
    assert recorded.is_file()
    project.runpytest("tests").assert_outcomes(passed=1)


def test_a_description_change_fails_with_a_diff(project: pytest.Pytester) -> None:
    """Changing the description shows the CMake difference in the failure."""
    project.runpytest("tests", "--update-cmake-snapshots").assert_outcomes(passed=1)
    project.makefile(".py", cmakelessfile=DESCRIPTION.replace("cpp_std=20", "cpp_std=23"))
    result = project.runpytest("tests")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*cxx_std_23*"])


def test_an_explicit_path_and_name_are_honoured(project: pytest.Pytester) -> None:
    """A path relative to the test file and a custom snapshot name both work."""
    (project.path / "tests" / "test_build.py").write_text(
        "def test_cmake(cmake_snapshot):\n    cmake_snapshot('../cmakelessfile.py', name='app')\n"
    )
    project.runpytest("tests", "--update-cmake-snapshots").assert_outcomes(passed=1)
    assert (project.path / "tests" / "snapshots" / "app" / "CMakeLists.txt.snapshot").is_file()


def test_the_nearest_description_is_found_above_the_tests(tmp_path: Path) -> None:
    """The search walks up from the test directory."""
    (tmp_path / "cmakelessfile.py").write_text("", encoding="utf-8")
    nested = tmp_path / "tests" / "unit"
    nested.mkdir(parents=True)
    assert nearest_description(nested) == tmp_path / "cmakelessfile.py"


def test_no_description_anywhere_says_how_to_pass_one(tmp_path: Path) -> None:
    """Outside any project the fixture explains the path argument."""
    with pytest.raises(FileNotFoundError, match="Pass the description's path"):
        nearest_description(tmp_path)


def test_loading_the_plugin_does_not_import_cmakeless() -> None:
    """pytest loads the plugin in every session, so it must stay cheap."""
    probe = "import sys, cmakeless_pytest; print('cmakeless' in sys.modules)"
    completed = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    )
    assert completed.stdout.strip() == "False"


def test_the_plugin_looks_for_the_same_description_name() -> None:
    """The plugin's copy of the file name matches the package's."""
    assert DESCRIPTION_NAME == BUILD_SCRIPT_NAME
