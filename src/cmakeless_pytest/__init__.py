"""pytest plugin: the cmake_snapshot fixture and the option that records snapshots.

pytest loads this module on its own once cmakeless is installed, so a test
asks for the fixture by name and imports nothing. It lives outside the
cmakeless package and imports cmakeless only when the fixture runs: pytest
loads plugins in every session, and most sessions never use the fixture.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pytest

UPDATE_OPTION = "--update-cmake-snapshots"

# The build description file name, repeated here so that finding it does not
# import cmakeless.
DESCRIPTION_NAME = "cmakelessfile.py"

# Parametrized test names carry brackets and spaces that are unsafe in paths.
_UNSAFE_PATH_CHARACTERS = re.compile(r"[^A-Za-z0-9_.-]")


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register the command-line option that records new snapshots.

    Args:
        parser: pytest's option parser.
    """
    parser.getgroup("cmakeless").addoption(
        UPDATE_OPTION,
        action="store_true",
        default=False,
        help="record the generated CMake as the new cmake_snapshot baseline",
    )


@pytest.fixture
def cmake_snapshot(request: pytest.FixtureRequest) -> Callable[..., None]:
    """Compare a description's generated CMake with snapshots/<test name>/.

    The returned callable takes the description path, relative to the test
    file, or nothing to use the nearest cmakelessfile.py at or above the
    test file, and an optional snapshot name.

    Args:
        request: pytest's request for the running test.

    Returns:
        The checking callable.
    """
    from cmakeless import assert_cmake_snapshot, load_project

    update = bool(request.config.getoption(UPDATE_OPTION))
    test_dir = request.path.parent
    default_name = _UNSAFE_PATH_CHARACTERS.sub("_", request.node.name)

    def check(script: str | Path | None = None, *, name: str | None = None) -> None:
        """Load the description and compare its CMake with the snapshot."""
        path = test_dir / script if script is not None else nearest_description(test_dir)
        snapshot = test_dir / "snapshots" / (name or default_name)
        assert_cmake_snapshot(load_project(path), snapshot, update=update)

    return check


def nearest_description(start: Path) -> Path:
    """Find the closest build description at or above a directory.

    Args:
        start: The directory to search from.

    Returns:
        The nearest cmakelessfile.py.

    Raises:
        FileNotFoundError: When no parent directory has one.
    """
    for directory in (start, *start.parents):
        candidate = directory / DESCRIPTION_NAME
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"cmake_snapshot() found no {DESCRIPTION_NAME} at or above {start}. Pass the "
        f"description's path, for example cmake_snapshot('../{DESCRIPTION_NAME}')."
    )
