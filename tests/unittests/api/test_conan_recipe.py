"""project_from_conanfile(): a Conan recipe owns the packages, cmakeless writes the CMake.

Conan is an external tool, so its recipe object is replaced by a minimal
stand-in carrying only the attributes a recipe has inside generate().
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from cmakeless import ConfigurationError, Project, project_from_conanfile


@dataclass
class FakeReference:
    """A package reference: name and version."""

    name: str
    version: str


@dataclass
class FakeCppInfo:
    """Package properties, as CMakeDeps reads them."""

    properties: Mapping[str, str] = field(default_factory=dict)

    def get_property(self, name: str) -> object:
        """Read one property, None when unset."""
        return self.properties.get(name)


@dataclass
class FakeDependency:
    """One resolved package."""

    ref: FakeReference
    cpp_info: FakeCppInfo = field(default_factory=FakeCppInfo)


@dataclass
class FakeHost:
    """The host context of the graph."""

    packages: list[FakeDependency]

    def items(self) -> Iterable[tuple[object, FakeDependency]]:
        """Pair each package with a placeholder requirement."""
        return [(object(), package) for package in self.packages]


@dataclass
class FakeDependencies:
    """The recipe's self.dependencies."""

    host: FakeHost


@dataclass
class FakeSettings:
    """The recipe's self.settings."""

    values: Mapping[str, str] = field(default_factory=dict)

    def get_safe(self, name: str) -> object:
        """Read one setting, None when the profile leaves it out."""
        return self.values.get(name)


@dataclass
class FakeConanfile:
    """The recipe as generate() sees it."""

    source_folder: str
    name: str | None = "myproject"
    version: object = "1.0"
    settings: FakeSettings = field(default_factory=FakeSettings)
    dependencies: FakeDependencies = field(default_factory=lambda: FakeDependencies(FakeHost([])))


def _package(name: str, version: str, **properties: str) -> FakeDependency:
    """Build one resolved package with optional CMakeDeps properties."""
    return FakeDependency(FakeReference(name, version), FakeCppInfo(properties))


def _recipe(project_dir: Path, *packages: FakeDependency, **settings: str) -> FakeConanfile:
    """A recipe rooted at the project directory with the given host packages."""
    return FakeConanfile(
        source_folder=str(project_dir),
        settings=FakeSettings(settings),
        dependencies=FakeDependencies(FakeHost(list(packages))),
    )


def _app(project: Project, *packages: str) -> None:
    """Add the sample executable depending on packages by bare name."""
    app = project.add_executable("myapp", sources=["src/main.cpp"])
    for package in packages:
        app.depends(package)


def test_the_project_takes_its_root_name_and_version_from_the_recipe(project_dir: Path) -> None:
    """The recipe's source folder, name, and version describe the project."""
    project = project_from_conanfile(_recipe(project_dir))
    assert project.root == project_dir.resolve()
    assert project.name == "myproject"
    assert project.package_manager == "provided"


@pytest.mark.parametrize(
    ("cppstd", "expected"), [("20", "cxx_std_20"), ("gnu23", "cxx_std_23"), (None, "cxx_std_17")]
)
def test_the_cpp_standard_follows_the_conan_profile(
    project_dir: Path, cppstd: str | None, expected: str
) -> None:
    """compiler.cppstd sets the standard, GNU dialects included; 17 otherwise."""
    settings = {"compiler.cppstd": cppstd} if cppstd is not None else {}
    project = project_from_conanfile(_recipe(project_dir, **settings))
    _app(project)
    (cmakelists,) = project.generate()
    assert expected in cmakelists.read_text(encoding="utf-8")


def test_bare_names_link_the_targets_cmakedeps_defines(project_dir: Path) -> None:
    """depends("fmt") takes the version from the graph and links fmt::fmt."""
    project = project_from_conanfile(_recipe(project_dir, _package("fmt", "11.2.0")))
    _app(project, "fmt")
    text = project.generate()[0].read_text(encoding="utf-8")
    assert "find_package(fmt 11.2.0 REQUIRED)" in text
    assert "PRIVATE fmt::fmt" in text


def test_recipe_properties_rename_the_config_file_and_target(project_dir: Path) -> None:
    """cmake_file_name and cmake_target_name win over the package name."""
    openssl = _package(
        "openssl", "3.4.1", cmake_file_name="OpenSSL", cmake_target_name="OpenSSL::SSL"
    )
    project = project_from_conanfile(_recipe(project_dir, openssl))
    _app(project, "openssl")
    text = project.generate()[0].read_text(encoding="utf-8")
    assert "find_package(OpenSSL 3.4.1 REQUIRED)" in text
    assert "PRIVATE OpenSSL::SSL" in text


def test_versions_cmake_cannot_compare_are_left_to_conan(project_dir: Path) -> None:
    """A date-style version is not passed to find_package(), which would reject it."""
    project = project_from_conanfile(_recipe(project_dir, _package("stb", "cci.20240531")))
    _app(project, "stb")
    text = project.generate()[0].read_text(encoding="utf-8")
    assert "find_package(stb REQUIRED)" in text


def test_generation_writes_no_lockfile(project_dir: Path) -> None:
    """Conan owns the pins, so only CMakeLists.txt is written."""
    project = project_from_conanfile(_recipe(project_dir, _package("fmt", "11.2.0")))
    _app(project, "fmt")
    written = project.generate()
    assert [path.name for path in written] == ["CMakeLists.txt"]
    assert not (project_dir / "cmakeless.lock").exists()


def test_packages_the_targets_never_require_stay_out_of_the_build(project_dir: Path) -> None:
    """Transitive graph packages are declared, never found or linked."""
    project = project_from_conanfile(_recipe(project_dir, _package("zlib", "1.3.1")))
    _app(project)
    assert "zlib" not in project.generate()[0].read_text(encoding="utf-8")


def test_a_version_that_contradicts_the_graph_is_rejected(project_dir: Path) -> None:
    """Pinning another version in depends() would build against the wrong package."""
    project = project_from_conanfile(_recipe(project_dir, _package("fmt", "11.2.0")))
    app = project.add_executable("myapp", sources=["src/main.cpp"])
    with pytest.raises(ConfigurationError, match=r"provided as version 11\.2\.0"):
        app.depends("fmt/10.2.1")


def test_explicit_arguments_override_the_recipe(project_dir: Path) -> None:
    """name, version, and cpp_std given by the caller win."""
    project = project_from_conanfile(
        _recipe(project_dir, **{"compiler.cppstd": "17"}), name="other", version="2.0", cpp_std=20
    )
    _app(project)
    text = project.generate()[0].read_text(encoding="utf-8")
    assert "project(other" in text
    assert "VERSION 2.0" in text
    assert "cxx_std_20" in text


def test_a_recipe_without_a_name_needs_one_passed(project_dir: Path) -> None:
    """Consumer recipes often declare no name; the error says how to give one."""
    recipe = _recipe(project_dir)
    recipe.name = None
    with pytest.raises(ConfigurationError, match="needs a project name"):
        project_from_conanfile(recipe)
