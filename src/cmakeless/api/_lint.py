"""The format and lint verbs: one policy decides the tools, checks, and files."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from cmakeless._version import __version__
from cmakeless.api import _context
from cmakeless.api.quality import Quality
from cmakeless.api.rules import Rules
from cmakeless.driver.checkers import (
    apply_format,
    belongs_to_project,
    check_format,
    format_style_argument,
    project_files,
    run_clang_tidy,
    run_cppcheck,
)
from cmakeless.driver.sarif import Finding, to_sarif
from cmakeless.driver.toolbox import TOOLBOX
from cmakeless.errors import ToolchainError

if TYPE_CHECKING:
    from cmakeless.api.project import Project

_COMPILE_COMMANDS = "compile_commands.json"
_EVERY_HEADER = "--header-filter=.*"


def run_format(project: Project) -> None:
    """Format every source and header, or report what is not formatted.

    Args:
        project: The project to format.
    """
    policy = project.quality or Quality()
    if not _context.active_run_options().check:
        changed = format_project(project, policy)
        for path in changed:
            print(f"  formatted {_relative(path, project.root)}")
        print(f"[cmakeless] {len(changed)} file(s) reformatted.")
        return
    names = misformatted_files(project, policy)
    for name in names:
        print(f"  would format {name}")
    print(f"[cmakeless] {len(names)} file(s) need formatting.")
    if names:
        sys.exit(1)


def format_project(project: Project, policy: Quality) -> list[Path]:
    """Rewrite every misformatted file.

    Args:
        project: The project.
        policy: Its quality policy.

    Returns:
        The files that changed.
    """
    return apply_format(project_files(project.root, policy.exclude), _style(project, policy))


def misformatted_files(project: Project, policy: Quality) -> list[str]:
    """Name every file clang-format would change.

    Args:
        project: The project.
        policy: Its quality policy.

    Returns:
        Root-relative file names, sorted.
    """
    files = project_files(project.root, policy.exclude)
    findings = check_format(files, _style(project, policy))
    return sorted({_relative(Path(finding.file), project.root) for finding in findings})


def _style(project: Project, policy: Quality) -> str:
    """Resolve the clang-format style the policy asks for.

    Args:
        project: The project.
        policy: Its quality policy.

    Returns:
        The --style argument.
    """
    named = policy.format if isinstance(policy.format, str) else None
    return format_style_argument(project.root, named)


def run_lint_report(project: Project) -> None:
    """Analyze every project source and report the findings.

    clang-tidy always runs. cppcheck joins when the project asked for it, so
    a description written before it existed reports what it always did.

    Args:
        project: The project being analyzed.

    Raises:
        ToolchainError: When clang-tidy is missing, or there is no compile
            database to read.
    """
    options = _context.active_run_options()
    prepared = project._prepare()
    project._configure(prepared.driver)
    findings = tidy_findings(project, prepared.build_dir, fix=options.fix)
    wanted = project.quality is not None and project.quality.cppcheck
    if wanted and TOOLBOX["cppcheck"].find() is None:
        hint = TOOLBOX["cppcheck"].install_hint()
        print(f"[cmakeless] cppcheck is not installed, so it was skipped: {hint}", file=sys.stderr)
    elif wanted or project._lint_cppcheck:
        findings += cppcheck_findings(project, prepared.build_dir)
    _write_lint_report(project, findings, options.report, options.output)
    if findings and options.exit_code:
        sys.exit(1)


def tidy_findings(project: Project, build_dir: Path, *, fix: bool = False) -> list[Finding]:
    """Run clang-tidy over the project's own sources.

    Args:
        project: The project.
        build_dir: A configured build tree.
        fix: True to apply suggested fixes.

    Returns:
        The findings in the project's own files.
    """
    return _own(
        project,
        run_clang_tidy(
            _project_sources(project, build_dir),
            command=_tidy_command(project),
            build_dir=build_dir,
            fix=fix,
            jobs=_context.active_run_options().jobs,
        ),
    )


def _tidy_command(project: Project) -> tuple[str, ...]:
    """Resolve the clang-tidy command: lint(), then the policy, then a default.

    Args:
        project: The project.

    Returns:
        The command and its check selection. The recommended checks apply only
        when the project has no .clang-tidy file to say otherwise.
    """
    if project._lint_clang_tidy:
        return project._lint_clang_tidy
    chosen = project.quality.tidy if project.quality is not None else True
    if isinstance(chosen, Rules):
        return (*chosen.command(), _EVERY_HEADER)
    if (project.root / ".clang-tidy").is_file():
        return ("clang-tidy",)
    return (*Rules.recommended().command(), _EVERY_HEADER)


def cppcheck_findings(project: Project, build_dir: Path) -> list[Finding]:
    """Run cppcheck over the project's own sources.

    Args:
        project: The project.
        build_dir: A configured build tree.

    Returns:
        The findings in the project's own files.
    """
    findings = run_cppcheck(
        build_dir,
        database=_compile_database(build_dir),
        extra=project._lint_cppcheck[1:],
        jobs=_context.active_run_options().jobs,
    )
    return _own(project, findings)


def _own(project: Project, findings: Iterable[Finding]) -> list[Finding]:
    """Keep only the findings in files this project is responsible for.

    Args:
        project: The project.
        findings: Everything a tool reported.

    Returns:
        The findings outside dependencies, build trees, and exclusions.
    """
    exclude = project.quality.exclude if project.quality is not None else ()
    return [
        finding
        for finding in findings
        if belongs_to_project(project.root / finding.file, project.root, exclude)
    ]


def _compile_database(build_dir: Path) -> Path:
    """Locate the compile database static analysis depends on.

    Args:
        build_dir: The configured build tree.

    Returns:
        The path of compile_commands.json.

    Raises:
        ToolchainError: When the generator wrote none. Reporting no findings
            would look like clean code that nothing had read.
    """
    database = build_dir / _COMPILE_COMMANDS
    if not database.is_file():
        raise ToolchainError(
            f"There is no {_COMPILE_COMMANDS} in {build_dir}, so no source can be analyzed. "
            f"Visual Studio and Xcode generators never write one; install Ninja with: "
            f"{TOOLBOX['ninja'].install_hint()}"
        )
    return database


def _project_sources(project: Project, build_dir: Path) -> list[Path]:
    """List the compiled sources that belong to the project itself.

    Args:
        project: The project.
        build_dir: The configured build tree, holding the compile database.

    Returns:
        Absolute source paths, excluding dependencies and generated files.
    """
    exclude = project.quality.exclude if project.quality is not None else ()
    sources = set()
    for entry in json.loads(_compile_database(build_dir).read_text(encoding="utf-8")):
        path = (Path(entry["directory"]) / entry["file"]).resolve()
        if belongs_to_project(path, project.root, exclude):
            sources.add(path)
    return sorted(sources)


def _write_lint_report(
    project: Project, findings: list[Finding], report: str, output: str | None
) -> None:
    """Print findings as text, or write them as SARIF.

    Args:
        project: The project, for its root.
        findings: The collected findings.
        report: "text" or "sarif".
        output: Where to write the SARIF file, or None for stdout.
    """
    if report == "sarif":
        sarif = to_sarif(findings, root=project.root, tool_version=__version__)
        document = json.dumps(sarif, indent=2)
        if output is None:
            print(document)
        else:
            Path(output).write_text(document + "\n", encoding="utf-8", newline="\n")
            print(f"[cmakeless] Wrote {len(findings)} finding(s) to {output}")
        return
    print_findings(findings, project.root)
    print(f"[cmakeless] {len(findings)} finding(s).")


def print_findings(findings: Iterable[Finding], root: Path) -> None:
    """Print findings in the file:line:column form editors turn into links.

    Args:
        findings: The findings.
        root: The project root, which paths are shown relative to.
    """
    for finding in findings:
        location = f"{_relative(Path(finding.file), root)}:{finding.line}:{finding.column}"
        print(f"{location}: {finding.level}: {finding.message} [{finding.check}]")


def _relative(path: Path, root: Path) -> str:
    """Shorten a path for display.

    Args:
        path: The path.
        root: The project root.

    Returns:
        The root-relative form, or the path itself when it lies elsewhere.
    """
    return (path.relative_to(root) if path.is_relative_to(root) else path).as_posix()
