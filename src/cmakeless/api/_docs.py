"""The docs verb: API documentation from comments, with no Doxyfile to write."""

from __future__ import annotations

import webbrowser
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from cmakeless.api import _context
from cmakeless.driver.checkers import project_files
from cmakeless.driver.doxygen import DoxygenJob, run_doxygen
from cmakeless.driver.sarif import Finding
from cmakeless.errors import ConfigurationError

if TYPE_CHECKING:
    from cmakeless.api.project import Project

_DEFAULT_MAIN_PAGE = "README.md"


@dataclass(frozen=True, slots=True)
class DocsSettings:
    """What project.docs() recorded.

    Attributes:
        inputs: Root-relative files or directories; empty for everything.
        main_page: The Markdown front page, or None to look for a README.
        require_documentation: True to warn about undocumented code.
        settings: Extra Doxyfile settings.
    """

    inputs: tuple[str, ...] = ()
    main_page: str | None = None
    require_documentation: bool = False
    settings: Mapping[str, str] = field(default_factory=dict)


def run_docs(project: Project) -> None:
    """Generate the documentation and say where it is.

    Args:
        project: The project to document.
    """
    front_page, findings = generate_docs(project)
    for finding in findings:
        print(f"{finding.file}:{finding.line}: {finding.level}: {finding.message}")
    print(f"[cmakeless] Wrote {front_page} ({len(findings)} warning(s))")
    if _context.active_run_options().open_result:
        webbrowser.open(front_page.as_uri())


def generate_docs(project: Project) -> tuple[Path, list[Finding]]:
    """Run Doxygen over the project.

    Args:
        project: The project to document.

    Returns:
        The front page, and Doxygen's warnings.

    Raises:
        ConfigurationError: When a named input or front page does not exist.
        ToolchainError: When Doxygen is missing or fails.
    """
    settings = project._docs
    exclude = project.quality.exclude if project.quality is not None else ()
    inputs = tuple(project.root / name for name in settings.inputs) or tuple(
        project_files(project.root, exclude)
    )
    main_page = project.root / (settings.main_page or _DEFAULT_MAIN_PAGE)
    required = [*inputs, *([main_page] if settings.main_page is not None else [])]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise ConfigurationError(f"project.docs() names files that do not exist: {missing}.")
    job = DoxygenJob(
        name=project.name,
        version=project.version,
        root=project.root,
        output=project.root / "build" / "docs",
        inputs=inputs,
        main_page=main_page if main_page.is_file() else None,
        require_documentation=settings.require_documentation,
        settings=settings.settings,
    )
    return run_doxygen(job)
