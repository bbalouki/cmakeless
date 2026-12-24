"""Resolution orchestration: one thread per dependency, one lockfile out.

Resolution sits between validate and emit in the pipeline. Workers only read
the frozen model and a lockfile snapshot; the lock write and the model
reassembly happen after the pool joins, single-threaded, so the resolver is
correct on GIL builds and fast on free-threaded ones. Results are keyed and
sorted by name, so thread completion order never leaks into the output.
"""

from __future__ import annotations

from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from cmakeless.deps.conan import ConanAdapter
from cmakeless.deps.fetchcontent import AutoAdapter
from cmakeless.deps.find_package import FindPackageAdapter, ProvidedAdapter
from cmakeless.deps.lockfile import LockedPackage, read_lockfile, write_lockfile
from cmakeless.deps.mirror import read_mirror_map
from cmakeless.deps.provider import (
    DependencyProvider,
    ResolutionContext,
    collect_tree_dependencies,
)
from cmakeless.deps.vcpkg import VcpkgAdapter
from cmakeless.model.nodes import DependencyModel, ProjectModel


def provider_for(package_manager: str) -> DependencyProvider:
    """Select the dependency provider Strategy for a package manager name.

    Args:
        package_manager: A validated PACKAGE_MANAGERS member.

    Returns:
        The adapter implementing that backend.
    """
    adapter_by_name: dict[str, type[DependencyProvider]] = {
        "auto": AutoAdapter,
        "find_package": FindPackageAdapter,
        "vcpkg": VcpkgAdapter,
        "conan": ConanAdapter,
        "provided": ProvidedAdapter,
    }
    return adapter_by_name[package_manager]()


def resolve_dependencies(
    model: ProjectModel,
    *,
    lock_path: Path,
    force: bool = False,
    provider: DependencyProvider | None = None,
    offline: bool = False,
    only: frozenset[str] | None = None,
    write_lock: bool = True,
) -> ProjectModel:
    """Resolve every dependency in the tree and write the lockfile.

    Args:
        model: The validated root project model.
        lock_path: The lockfile location, usually <root>/cmakeless.lock.
        force: True to refresh pins instead of reusing locked entries.
        provider: A replacement provider, used by tests; None selects one
            from the model's package_manager.
        offline: True to require every dependency to resolve without any
            network access (from the lockfile or a registry-curated hash;
            see AutoAdapter._pin()), after which a mirror-map entry (from
            'cmakeless vendor') swaps in the local URL a build actually
            fetches from, if the package has one.
        only: With force, the package names to refresh; None refreshes all.
        write_lock: False to leave cmakeless.lock untouched, so a read-only
            inspection never edits the project.

    Returns:
        The model with every dependency completed; the same model when the
        tree has no dependencies (and then no lockfile is written). Providers
        that do not record a lock also leave the lockfile alone.

    Raises:
        DependencyError: When any dependency cannot be resolved.
        ToolchainError: When the backend's tooling is missing.
    """
    dependencies = collect_tree_dependencies(model)
    if not dependencies:
        return model
    if provider is None:
        provider = provider_for(model.package_manager)
    context = ResolutionContext(
        root_dir=lock_path.parent,
        lock=read_lockfile(lock_path),
        force=force,
        offline=offline,
        mirror=read_mirror_map(lock_path.parent),
        strict=model.supply_chain == "strict",
        only=only,
    )
    resolved = _resolve_parallel(provider, dependencies, context)
    if write_lock and provider.records_lock:
        _write_resolved_lock(lock_path, resolved, provider, context)
    # The mirror map only ever substitutes the URL a *build* fetches from;
    # applying it after the lockfile is already written keeps cmakeless.lock
    # recording the canonical upstream pin, never a machine-local vendor path.
    emitted = _apply_mirror(resolved, context.mirror)
    return _replace_dependencies(model, emitted)


def _write_resolved_lock(
    lock_path: Path,
    resolved: dict[str, DependencyModel],
    provider: DependencyProvider,
    context: ResolutionContext,
) -> None:
    """Record every resolved pin in cmakeless.lock.

    Args:
        lock_path: The lockfile location.
        resolved: Completed dependencies keyed by name.
        provider: The backend that resolved them.
        context: The resolution context, for the vcpkg baseline.
    """
    packages = {
        name: _locked_package(dependency, provider.name)
        for name, dependency in sorted(resolved.items())
    }
    write_lockfile(lock_path, packages, vcpkg_baseline=provider.lock_baseline(context))


def _apply_mirror(
    resolved: dict[str, DependencyModel], mirror: Mapping[str, str]
) -> dict[str, DependencyModel]:
    """Swap in each mirrored package's local URL, for emission only.

    Args:
        resolved: Completed dependencies keyed by name.
        mirror: Package name to local/mirror URL, from cmakeless.mirror.json.

    Returns:
        A copy of ``resolved`` with mirrored packages' URLs replaced.
    """
    return {
        name: replace(dependency, url=mirror[name]) if name in mirror else dependency
        for name, dependency in resolved.items()
    }


def _resolve_parallel(
    provider: DependencyProvider,
    dependencies: list[DependencyModel],
    context: ResolutionContext,
) -> dict[str, DependencyModel]:
    """Resolve all dependencies concurrently, one thread each.

    Args:
        provider: The backend adapter to resolve with.
        dependencies: The deduplicated dependencies to resolve.
        context: Lockfile contents and resolution flags, shared read-only.

    Returns:
        Completed dependencies keyed by name.

    Raises:
        DependencyError: The first resolution failure, re-raised.
    """
    with ThreadPoolExecutor(max_workers=len(dependencies)) as pool:
        completed = pool.map(lambda dep: provider.resolve(dep, context), dependencies)
        return {dependency.name: dependency for dependency in completed}


def _locked_package(dependency: DependencyModel, backend: str) -> LockedPackage:
    """Turn one resolved dependency into its lockfile record.

    Args:
        dependency: The completed dependency.
        backend: The provider name that resolved it.

    Returns:
        The lockfile record.
    """
    assert dependency.cmake_name is not None, "resolution must fill cmake_name"
    return LockedPackage(
        name=dependency.name,
        version=dependency.version,
        backend=backend,
        cmake_name=dependency.cmake_name,
        targets=dependency.link_targets,
        url=dependency.url,
        sha256=dependency.sha256,
        pin_source=dependency.pin_source,
    )


def _replace_dependencies(
    model: ProjectModel, resolved: dict[str, DependencyModel]
) -> ProjectModel:
    """Rebuild the frozen tree with every dependency completed.

    Args:
        model: The project node to rebuild.
        resolved: Completed dependencies keyed by name.

    Returns:
        A copy of the node with its own and its subprojects' dependencies
        replaced.
    """
    return replace(
        model,
        dependencies=tuple(resolved[dependency.name] for dependency in model.dependencies),
        subprojects=tuple(
            replace(subproject, project=_replace_dependencies(subproject.project, resolved))
            for subproject in model.subprojects
        ),
    )
