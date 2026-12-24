"""Describe a project from inside a Conan 2 recipe's generate() method.

Conan keeps the dependency graph and the build lifecycle; cmakeless only
writes the CMakeLists.txt that Conan's CMake helper then configures. Nothing
here imports Conan: the recipe object is read through the few attributes
listed in the protocols below, so cmakeless keeps working without Conan.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from cmakeless.api.profiles import Profile
from cmakeless.api.project import Project
from cmakeless.errors import ConfigurationError

# The C++ standard used when the Conan profile does not set compiler.cppstd.
_DEFAULT_CPP_STD = 17


class _ConanReference(Protocol):
    """The name and version of one package in the Conan graph."""

    name: str
    version: object


class _ConanCppInfo(Protocol):
    """The package information CMakeDeps reads its CMake names from."""

    def get_property(self, name: str) -> object:
        """Read one package property, or None when the recipe left it unset."""


class _ConanDependency(Protocol):
    """One resolved package as a recipe sees it in self.dependencies."""

    ref: _ConanReference
    cpp_info: _ConanCppInfo


class _ConanHostDependencies(Protocol):
    """The host context of the dependency graph: what the build links."""

    def items(self) -> Iterable[tuple[object, _ConanDependency]]:
        """Pair each requirement with its resolved package."""


class _ConanDependencies(Protocol):
    """The recipe's self.dependencies collection."""

    @property
    def host(self) -> _ConanHostDependencies:
        """The host packages."""


class _ConanSettings(Protocol):
    """The recipe's self.settings collection."""

    def get_safe(self, name: str) -> object:
        """Read one setting, or None when the profile does not define it."""


class _Conanfile(Protocol):
    """The ConanFile attributes a recipe has by the time generate() runs."""

    name: str | None
    version: object
    source_folder: str | None
    settings: _ConanSettings
    dependencies: _ConanDependencies


def project_from_conanfile(
    conanfile: _Conanfile,
    *,
    name: str | None = None,
    version: str | None = None,
    cpp_std: int | None = None,
    warnings: str = "default",
    c_std: int | None = None,
    profile: Profile | None = None,
) -> Project:
    """Start a Project whose packages come from the recipe's Conan graph.

    Call it from generate(), after Conan has resolved the graph. Every host
    package is declared with dependencies.provide(), so targets require it by
    its bare name and never repeat the version written in requires. The
    project writes no cmakeless.lock and emits plain find_package() calls,
    which the CMakeDeps generator satisfies.

    Args:
        conanfile: The recipe object, usually self.
        name: The CMake project name, or None for the recipe's name.
        version: The project version, or None for the recipe's version.
        cpp_std: The C++ standard, or None for the profile's
            compiler.cppstd (17 when the profile sets none).
        warnings: Warning preset ("max", "strict", "default", or "none").
        c_std: The C standard C sources compile with, or None.
        profile: A Profile applied to every target, or None.

    Returns:
        A Project rooted at the recipe's source folder.

    Raises:
        ConfigurationError: When neither name nor the recipe gives a project
            name.
    """
    project = Project(
        _project_name(conanfile, name),
        version=version or _text(conanfile.version) or "0.1.0",
        cpp_std=cpp_std or _profile_cpp_std(conanfile.settings),
        warnings=warnings,
        root=Path(conanfile.source_folder) if conanfile.source_folder else None,
        c_std=c_std,
        profile=profile,
    )
    project.package_manager = "provided"
    for _requirement, dependency in conanfile.dependencies.host.items():
        _provide(project, dependency)
    return project


def _project_name(conanfile: _Conanfile, name: str | None) -> str:
    """Pick the project name from the argument or the recipe.

    Args:
        conanfile: The recipe object.
        name: The explicit name, or None.

    Returns:
        The project name.

    Raises:
        ConfigurationError: When neither source has one, which happens in
            consumer recipes that declare no name attribute.
    """
    chosen = name or conanfile.name
    if not chosen:
        raise ConfigurationError(
            "project_from_conanfile() needs a project name: the recipe has no name "
            'attribute. Pass one, for example project_from_conanfile(self, name="app").'
        )
    return chosen


def _profile_cpp_std(settings: _ConanSettings) -> int:
    """Read the C++ standard from the profile's compiler.cppstd setting.

    Args:
        settings: The recipe's settings.

    Returns:
        The standard number; GNU dialects such as "gnu20" map to 20.
    """
    cppstd = _text(settings.get_safe("compiler.cppstd")).removeprefix("gnu")
    return int(cppstd) if cppstd.isdigit() else _DEFAULT_CPP_STD


def _provide(project: Project, dependency: _ConanDependency) -> None:
    """Declare one Conan package under the CMake names CMakeDeps generates.

    CMakeDeps names the config file after the package and the global target
    "name::name" unless the recipe sets cmake_file_name or cmake_target_name.

    Args:
        project: The project to declare the package on.
        dependency: The resolved Conan package.
    """
    name = dependency.ref.name
    file_name = _text(dependency.cpp_info.get_property("cmake_file_name")) or name
    target = _text(dependency.cpp_info.get_property("cmake_target_name")) or f"{name}::{name}"
    project.dependencies.provide(
        name, _text(dependency.ref.version), cmake_name=file_name, targets=[target]
    )


def _text(value: object) -> str:
    """Render a Conan value (a Version, a str, or None) as text.

    Args:
        value: The value to render.

    Returns:
        Its string form, or "" for None.
    """
    return "" if value is None else str(value)
