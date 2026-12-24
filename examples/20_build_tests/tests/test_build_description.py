"""Unit tests for cmakelessfile.py: they need no compiler and no CMake.

Record the snapshot once with 'pytest tests --update-cmake-snapshots', review
it, and commit it; from then on every CMake change shows up as a diff.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from cmakeless import ProjectView, load_project

DESCRIPTION = Path(__file__).resolve().parents[1] / "cmakelessfile.py"


@pytest.fixture
def project() -> ProjectView:
    """The build description, loaded without building."""
    return load_project(DESCRIPTION)


def test_the_app_and_the_checks_link_the_geometry_library(project: ProjectView) -> None:
    """Both consumers use the library instead of compiling its sources again."""
    assert project.target("shapes").links_to("geometry")
    assert project.target("geometry_checks").links_to("geometry")
    assert project.target("geometry").kind == "static library"


def test_every_target_is_hardened_on_every_compiler(project: ProjectView) -> None:
    """The team policy: no target ships without control-flow and stack protection."""
    for name in project.target_names:
        cmake = project.target(name).cmake()
        assert "/guard:cf" in cmake, f"{name} lacks MSVC control-flow guard"
        assert "-fstack-protector-strong" in cmake, f"{name} lacks the GCC stack protector"


def test_the_library_has_a_test(project: ProjectView) -> None:
    """A library without a test target fails review before it fails in production."""
    kinds = {project.target(name).kind for name in project.target_names}
    assert "test" in kinds


def test_the_generated_cmake_matches_the_reviewed_snapshot(
    cmake_snapshot: Callable[..., None],
) -> None:
    """Any change to the generated CMake must be recorded on purpose."""
    cmake_snapshot(DESCRIPTION)
