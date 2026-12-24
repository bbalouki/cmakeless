"""Unit tests for build descriptions: load one, inspect it, snapshot its CMake.

Loading a description runs it the way a parent project loads a subproject:
project.build() only registers the project. Nothing configures, compiles,
touches the network, or writes into the project, so these tests run in
milliseconds on a machine without CMake or a compiler.
"""

from __future__ import annotations

import difflib
import runpy
from collections.abc import Mapping
from pathlib import Path

from cmakeless._constants import BUILD_SCRIPT_NAME
from cmakeless._version import __version__
from cmakeless.api import _context
from cmakeless.api.project import Project
from cmakeless.deps.provider import collect_tree_dependencies
from cmakeless.deps.resolver import resolve_dependencies
from cmakeless.emitter.cmake_emitter import emit_target_section, emit_tree
from cmakeless.errors import ConfigurationError
from cmakeless.model.nodes import (
    CompiledModel,
    ExecutableModel,
    LibraryModel,
    ProjectModel,
    PythonModuleModel,
    TestModel,
)

# Stamped into snapshot headers instead of the real version, so upgrading
# cmakeless alone never invalidates a recorded snapshot.
SNAPSHOT_TOOL_VERSION = "<version>"

# Appended to every recorded file name: projects routinely gitignore generated
# CMakeLists.txt files, which would otherwise silently drop the snapshot too.
SNAPSHOT_SUFFIX = ".snapshot"


class TargetView:
    """A read-only view of one target, for assertions in tests.

    Attributes:
        name: The target name (read-only property).
        kind: "executable", "test", "python module", "fuzz target", or
            "<kind> library" such as "static library" (read-only property).
        sources: Project-relative source paths, globs expanded (read-only
            property).
        links: Every linked name: project libraries, imported targets such
            as "fmt::fmt", system libraries, and frameworks (read-only
            property).
        defines: Preprocessor definitions as "NAME" or "NAME=value"
            (read-only property).
        model: The frozen target node, for anything the view does not cover
            (read-only property).
    """

    def __init__(self, project: ProjectModel, target: CompiledModel) -> None:
        """Wrap one frozen target of a frozen project.

        Args:
            project: The project that owns the target.
            target: The target node.
        """
        self._project = project
        self._target = target

    @property
    def name(self) -> str:
        """The target name."""
        return self._target.name

    @property
    def kind(self) -> str:
        """What the target builds, in words."""
        return _kind(self._project, self._target)

    @property
    def sources(self) -> tuple[str, ...]:
        """Project-relative source paths with forward slashes."""
        return tuple(path.as_posix() for path in self._target.sources)

    @property
    def links(self) -> tuple[str, ...]:
        """Every name this target links, in declaration order."""
        return tuple(link.target for link in self._target.links)

    @property
    def defines(self) -> tuple[str, ...]:
        """Preprocessor definitions, as they would appear on a command line."""
        return tuple(
            define.name if define.value is None else f"{define.name}={define.value}"
            for define in self._target.defines
        )

    @property
    def model(self) -> CompiledModel:
        """The frozen target node."""
        return self._target

    def links_to(self, name: str) -> bool:
        """Tell whether the target links a library, imported target, or system library.

        Args:
            name: A project library name, an imported target such as
                "fmt::fmt", or a system library name.

        Returns:
            True when any link edge names it, guarded edges included.
        """
        return name in self.links

    def cmake(self) -> str:
        """Generate exactly the CMake this target contributes.

        Returns:
            The target's section of the generated CMakeLists.txt.
        """
        section = emit_target_section(self._project, self.name, tool_version=__version__)
        assert section is not None, "a viewed target always belongs to its project"
        return section

    def __repr__(self) -> str:
        """Developer-facing representation.

        Returns:
            The target's name and kind.
        """
        return f"TargetView(name={self.name!r}, kind={self.kind!r})"


class ProjectView:
    """A read-only view of a loaded build description, for assertions in tests.

    Attributes:
        project: The underlying Project, as the description built it
            (read-only property).
        model: The frozen, validated project node (read-only property).
        name: The CMake project name (read-only property).
        version: The project version (read-only property).
        target_names: Every target name, tests and Python modules included
            (read-only property).
        dependencies: Package name to required version across the whole
            tree (read-only property).
    """

    def __init__(self, project: Project) -> None:
        """Freeze and validate a project so tests see what a build would see.

        Args:
            project: The project to view.

        Raises:
            ConfigurationError: When the description is invalid.
        """
        self._project = project
        self._model = project.freeze()

    @property
    def project(self) -> Project:
        """The underlying Project."""
        return self._project

    @property
    def model(self) -> ProjectModel:
        """The frozen project node."""
        return self._model

    @property
    def name(self) -> str:
        """The CMake project name."""
        return self._model.name

    @property
    def version(self) -> str:
        """The project version."""
        return self._model.version

    @property
    def target_names(self) -> tuple[str, ...]:
        """Every target name, in a stable order."""
        return tuple(target.name for target in self._model.all_targets())

    @property
    def dependencies(self) -> dict[str, str]:
        """Package name to required version across the whole tree."""
        return {dep.name: dep.version for dep in collect_tree_dependencies(self._model)}

    def target(self, name: str) -> TargetView:
        """Look up one target of this project.

        Args:
            name: The target name.

        Returns:
            The view of that target.

        Raises:
            LookupError: When the project has no target by that name.
        """
        for target in self._model.all_targets():
            if target.name == name:
                return TargetView(self._model, target)
        known = ", ".join(sorted(self.target_names)) or "none"
        raise LookupError(f"Project {self.name!r} has no target {name!r}. Targets: {known}.")

    def subproject(self, path: str | Path) -> ProjectView:
        """Look up one mounted subproject.

        Args:
            path: The directory passed to add_subproject().

        Returns:
            The view of the child project.

        Raises:
            LookupError: When no subproject is mounted at that path.
        """
        wanted = Path(path)
        for directory, child, _when in self._project._subprojects:
            if directory == wanted:
                return ProjectView(child)
        known = ", ".join(d.as_posix() for d, _c, _w in self._project._subprojects) or "none"
        raise LookupError(f"No subproject at {wanted.as_posix()!r}. Subprojects: {known}.")

    def cmake(self, *, tool_version: str | None = None) -> dict[str, str]:
        """Generate every build file the description would write.

        Dependencies resolve offline from cmakeless.lock or registry pins,
        and the lockfile is never rewritten.

        Args:
            tool_version: The version stamped into header comments, or None
                for the running cmakeless version.

        Returns:
            File text keyed by its project-relative path, with forward
            slashes, for example "CMakeLists.txt".

        Raises:
            DependencyError: When a dependency has no offline pin yet; run
                'cmakeless lock' once and commit the lockfile.
        """
        resolved = resolve_dependencies(
            self._model, lock_path=self._project.lock_path, offline=True, write_lock=False
        )
        files = emit_tree(resolved, tool_version=tool_version or __version__)
        return {path.as_posix(): text for path, text in sorted(files.items())}

    def __repr__(self) -> str:
        """Developer-facing representation.

        Returns:
            The project's name and target names.
        """
        return f"ProjectView(name={self.name!r}, targets={list(self.target_names)!r})"


def load_project(script: str | Path = BUILD_SCRIPT_NAME) -> ProjectView:
    """Run a build description without building, and view the project it describes.

    Args:
        script: The description to load, relative to the working directory
            unless absolute.

    Returns:
        A view of the one Project the description constructs.

    Raises:
        ConfigurationError: When the file is missing, describes a number of
            projects other than one, or is invalid.
    """
    path = Path(script).resolve()
    if not path.is_file():
        raise ConfigurationError(
            f"load_project() found no build description at {path}. Pass the path of a "
            f"{BUILD_SCRIPT_NAME}, for example load_project('{BUILD_SCRIPT_NAME}')."
        )
    with _context.loading_script(path), _context.capturing_projects() as captured:
        runpy.run_path(str(path))
    if len(captured) != 1:
        raise ConfigurationError(
            f"load_project() expects {path.name} to describe exactly one Project, found "
            f"{len(captured)}. Load each project's own {BUILD_SCRIPT_NAME} instead."
        )
    return ProjectView(captured[0])


def assert_cmake_snapshot(
    project: ProjectView, directory: str | Path, *, update: bool = False
) -> None:
    """Fail when the generated build files differ from a recorded snapshot.

    The snapshot is a directory holding one file per generated file, named
    after it with a ".snapshot" suffix. Review and commit it like code: a
    diff then shows exactly how a change to the description changes the CMake.

    Args:
        project: The loaded description.
        directory: The snapshot directory.
        update: True to record the current output as the new snapshot.

    Raises:
        AssertionError: When the snapshot is missing or differs, with a
            unified diff of every changed file.
    """
    root = Path(directory)
    files = project.cmake(tool_version=SNAPSHOT_TOOL_VERSION)
    if update:
        _record_snapshot(root, files)
        return
    recorded = _read_snapshot(root)
    if not recorded:
        raise AssertionError(
            f"No CMake snapshot at {root}. Record one with update=True (pytest "
            f"--update-cmake-snapshots), review it, and commit it."
        )
    problems = _snapshot_differences(recorded, files)
    if problems:
        raise AssertionError(
            f"The generated CMake differs from the snapshot at {root}. If the change is "
            f"intended, record it with update=True (pytest --update-cmake-snapshots).\n"
            + "\n".join(problems)
        )


def _kind(project: ProjectModel, target: CompiledModel) -> str:
    """Name what a target builds.

    Args:
        project: The owning project, to tell fuzz targets from executables.
        target: The target node.

    Returns:
        The kind in words.
    """
    if isinstance(target, LibraryModel):
        return f"{target.kind.value.replace('_', '-')} library"
    if isinstance(target, TestModel):
        return "test"
    if isinstance(target, PythonModuleModel):
        return "python module"
    assert isinstance(target, ExecutableModel)
    return "fuzz target" if target in project.fuzz_targets else "executable"


def _read_snapshot(root: Path) -> dict[str, str]:
    """Read every recorded file under a snapshot directory.

    Args:
        root: The snapshot directory.

    Returns:
        File text keyed by the generated file's relative path; empty when
        nothing is recorded.
    """
    if not root.is_dir():
        return {}
    return {
        path.relative_to(root).as_posix().removesuffix(SNAPSHOT_SUFFIX): path.read_text(
            encoding="utf-8"
        )
        for path in sorted(root.rglob(f"*{SNAPSHOT_SUFFIX}"))
        if path.is_file()
    }


def _record_snapshot(root: Path, files: Mapping[str, str]) -> None:
    """Replace a snapshot directory's contents with the given files.

    Args:
        root: The snapshot directory, created when missing.
        files: File text keyed by relative path.
    """
    for stale in set(_read_snapshot(root)) - set(files):
        (root / f"{stale}{SNAPSHOT_SUFFIX}").unlink()
    for relative, text in files.items():
        path = root / f"{relative}{SNAPSHOT_SUFFIX}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")


def _snapshot_differences(recorded: Mapping[str, str], files: Mapping[str, str]) -> list[str]:
    """Describe how generated files differ from a snapshot.

    Args:
        recorded: The snapshot's files.
        files: The freshly generated files.

    Returns:
        One entry per difference: a unified diff, or a missing or extra file.
    """
    gone = sorted(set(recorded) - set(files))
    added = sorted(set(files) - set(recorded))
    problems = [f"- {name}: no longer generated" for name in gone]
    problems += [f"+ {name}: generated but not in the snapshot" for name in added]
    for name in sorted(set(recorded) & set(files)):
        if recorded[name] != files[name]:
            diff = difflib.unified_diff(
                recorded[name].splitlines(keepends=True),
                files[name].splitlines(keepends=True),
                fromfile=f"snapshot/{name}",
                tofile=f"generated/{name}",
            )
            problems.append("".join(diff))
    return problems
