"""Runs the source checkers (clang-format, clang-tidy, cppcheck, codespell)."""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from cmakeless.driver.sarif import Finding, parse_clang_tidy
from cmakeless.driver.toolbox import TOOLBOX
from cmakeless.errors import ToolchainError

# The house style used when a project ships no .clang-format of its own.
FORMAT_STYLE: Mapping[str, str | int | bool] = {
    "BasedOnStyle": "Google",
    "Language": "Cpp",
    "Standard": "Latest",
    "IndentWidth": 4,
    "Cpp11BracedListStyle": True,
    "SpaceBeforeCpp11BracedList": True,
    "AlignConsecutiveAssignments": True,
    "AlignConsecutiveDeclarations": True,
    "AllowShortBlocksOnASingleLine": False,
    "AllowShortIfStatementsOnASingleLine": False,
    "PointerAlignment": "Left",
    "ColumnLimit": 100,
    "AlignAfterOpenBracket": "BlockIndent",
    "ContinuationIndentWidth": 4,
    "BinPackParameters": False,
    "BinPackArguments": False,
    "AllowAllParametersOfDeclarationOnNextLine": True,
    "AllowAllArgumentsOnNextLine": True,
    "AllowAllConstructorInitializersOnNextLine": True,
    "ConstructorInitializerAllOnOneLineOrOnePerLine": True,
    "PenaltyBreakBeforeFirstCallParameter": 1,
    "MaxEmptyLinesToKeep": 1,
}

SOURCE_SUFFIXES: frozenset[str] = frozenset(
    (
        *(".c", ".cc", ".cpp", ".cppm", ".cxx", ".c++", ".ixx", ".mpp", ".cu"),
        *(".h", ".hh", ".hpp", ".hxx", ".h++", ".inl", ".ipp", ".tpp"),
    )
)

# Directories that hold other people's code or generated output.
_SKIPPED_DIRECTORIES: frozenset[str] = frozenset(
    (
        *("build", "out", "vendor", "third_party", "external", "extern", "_deps"),
        *("node_modules", "vcpkg_installed", "venv", "__pycache__"),
    )
)

_BUILD_TREE_MARKER = "CMakeCache.txt"
_FILES_PER_COMMAND = 50
_ERROR_TAIL = 800
_CPPCHECK_ENABLED = "warning,performance,portability"
_CPPCHECK_TEMPLATE = "{file}:{line}:{column}: {severity}: {message} [{id}]"

_CPPCHECK_LINE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?P<column>\d+): (?P<severity>\w+): "
    r"(?P<message>.*) \[(?P<check>\w+)\]$",
    re.MULTILINE,
)
_CODESPELL_LINE = re.compile(r"^(?P<file>.+?):(?P<line>\d+): (?P<message>.+ ==> .+)$", re.MULTILINE)


def project_files(root: Path, exclude: Sequence[str] = ()) -> list[Path]:
    """List the C and C++ files that belong to a project.

    Build trees, vendored code, and hidden directories are never entered.

    Args:
        root: The project root.
        exclude: Extra root-relative glob patterns to leave out.

    Returns:
        Absolute paths of sources and headers, sorted.
    """
    files: list[Path] = []
    for directory, children, names in os.walk(root):
        here = Path(directory)
        if here != root and _BUILD_TREE_MARKER in names:
            children.clear()
            continue
        children[:] = [child for child in children if not _is_foreign_directory(child)]
        files.extend(here / name for name in names if Path(name).suffix in SOURCE_SUFFIXES)
    return sorted(path for path in files if belongs_to_project(path, root, exclude))


def belongs_to_project(path: Path, root: Path, exclude: Sequence[str] = ()) -> bool:
    """Tell whether a file is the project's own code, which checks apply to.

    Args:
        path: The file.
        root: The project root the patterns are relative to.
        exclude: Glob patterns to leave out; a bare directory name covers
            everything in it.

    Returns:
        False for files outside the root, vendored or generated ones, and
        ones an exclusion matches.
    """
    if not path.is_relative_to(root):
        return False
    relative = path.relative_to(root)
    if any(_is_foreign_directory(part) for part in relative.parts[:-1]):
        return False
    name = relative.as_posix()
    patterns = [pattern.rstrip("/") for pattern in exclude]
    return not any(
        fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(name, f"{pattern}/*")
        for pattern in patterns
    )


def _is_foreign_directory(name: str) -> bool:
    """Tell whether a directory name marks code the project does not own.

    Args:
        name: The directory's own name.

    Returns:
        True for build trees, vendored code, and hidden directories.
    """
    return name in _SKIPPED_DIRECTORIES or name.startswith((".", "cmake-build-"))


def format_style_argument(root: Path, named_style: str | None = None) -> str:
    """Choose the --style argument: named, the project's own file, or the default.

    Args:
        root: The project root.
        named_style: A style clang-format knows by name, or None.

    Returns:
        The complete argument.
    """
    if named_style is not None:
        return f"--style={named_style}"
    for directory in (root, *root.parents):
        if any((directory / name).is_file() for name in (".clang-format", "_clang-format")):
            return "--style=file"
        if (directory / ".git").exists():
            break
    return f"--style={json.dumps(FORMAT_STYLE)}"


def render_format_file() -> str:
    """Write the house style as the .clang-format file editors read.

    Returns:
        The file's text.
    """
    lines = (
        f"{key}: {str(value).lower() if isinstance(value, bool) else value}"
        for key, value in FORMAT_STYLE.items()
    )
    return "\n".join(("---", *lines)) + "\n"


def check_format(files: Sequence[Path], style: str) -> list[Finding]:
    """Find every place clang-format would change.

    Args:
        files: The files to check.
        style: The --style argument.

    Returns:
        One finding per misformatted location.

    Raises:
        ToolchainError: When clang-format is missing or fails.
    """
    tool = _require("clang-format")
    commands = [[tool, style, "--dry-run", *chunk] for chunk in _chunks(files)]
    findings = _collect(commands, parse_clang_tidy)
    return [replace(each, tool="clang-format", check="clang-format") for each in findings]


def apply_format(files: Sequence[Path], style: str) -> list[Path]:
    """Rewrite the files clang-format would change.

    Args:
        files: The files to format.
        style: The --style argument.

    Returns:
        The files that were rewritten, sorted.

    Raises:
        ToolchainError: When clang-format is missing or fails.
    """
    changed = sorted({Path(finding.file) for finding in check_format(files, style)})
    tool = _require("clang-format")
    _collect([[tool, style, "-i", *chunk] for chunk in _chunks(changed)], parse_clang_tidy)
    return changed


def run_clang_tidy(
    sources: Sequence[Path],
    *,
    command: Sequence[str],
    build_dir: Path,
    fix: bool = False,
    jobs: int | None = None,
) -> list[Finding]:
    """Run clang-tidy over every source, several at a time.

    Args:
        sources: The compiled sources.
        command: The clang-tidy command and its check selection.
        build_dir: The tree holding compile_commands.json.
        fix: True to apply suggested fixes. Runs one file at a time, because
            two processes rewriting the same header would corrupt it.
        jobs: How many to run at once, or None for one per processor.

    Returns:
        The findings, each reported once however many sources include it.

    Raises:
        ToolchainError: When clang-tidy is missing or fails.
    """
    tool = _require("clang-tidy", program=command[0])
    base = [tool, *command[1:], "-p", str(build_dir)]
    if fix:
        base.append("--fix")
    commands = [[*base, str(source)] for source in sources]
    return _collect(commands, parse_clang_tidy, jobs=1 if fix else jobs)


def run_cppcheck(
    build_dir: Path, *, database: Path, extra: Sequence[str] = (), jobs: int | None = None
) -> list[Finding]:
    """Run cppcheck over a compile database.

    Args:
        build_dir: The build tree, whose fetched dependencies are skipped.
        database: The compile_commands.json to analyze.
        extra: Additional cppcheck arguments.
        jobs: How many files to analyze at once, or None for one per processor.

    Returns:
        The findings.

    Raises:
        ToolchainError: When cppcheck is missing or fails.
    """
    command = [_require("cppcheck"), f"--project={database}", f"--enable={_CPPCHECK_ENABLED}"]
    command += ["--quiet", "--inline-suppr", f"--template={_CPPCHECK_TEMPLATE}"]
    command += [f"-i{build_dir}", "-j", str(jobs or _processors()), *extra]
    return _collect([command], parse_cppcheck)


def parse_cppcheck(output: str) -> list[Finding]:
    """Extract findings from cppcheck output written with this module's template.

    Args:
        output: cppcheck's combined output.

    Returns:
        The findings, in output order.
    """
    return [
        Finding(
            file=match["file"],
            line=int(match["line"]),
            column=int(match["column"]),
            level="error" if match["severity"] == "error" else "warning",
            message=match["message"],
            check=match["check"],
            tool="cppcheck",
        )
        for match in _CPPCHECK_LINE.finditer(output)
    ]


def run_codespell(files: Sequence[Path]) -> list[Finding]:
    """Look for common misspellings in comments, strings, and names.

    Args:
        files: The files to read.

    Returns:
        One finding per misspelling, with the suggested word.

    Raises:
        ToolchainError: When codespell is missing or fails.
    """
    tool = _require("codespell")
    return _collect([[tool, *chunk] for chunk in _chunks(files)], parse_codespell)


def parse_codespell(output: str) -> list[Finding]:
    """Extract findings from codespell output.

    Args:
        output: codespell's combined output.

    Returns:
        The findings, in output order.
    """
    return [
        Finding(
            file=match["file"],
            line=int(match["line"]),
            column=1,
            level="warning",
            message=match["message"],
            check="spelling",
            tool="codespell",
        )
        for match in _CODESPELL_LINE.finditer(output)
    ]


def _collect(
    commands: Sequence[Sequence[str]],
    parse: Callable[[str], list[Finding]],
    *,
    jobs: int | None = None,
) -> list[Finding]:
    """Run commands side by side and gather what they report, without repeats.

    Args:
        commands: The command lines.
        parse: Turns one command's output into findings.
        jobs: How many to run at once, or None for one per processor.

    Returns:
        The findings, in command order.

    Raises:
        ToolchainError: When a command fails and reports no finding, which
            means the tool broke rather than that the code is clean.
    """
    findings: dict[Finding, None] = {}
    with ThreadPoolExecutor(max_workers=jobs or _processors()) as pool:
        for completed in pool.map(_run, commands):
            output = f"{completed.stdout}\n{completed.stderr}"
            reported = parse(output)
            if completed.returncode != 0 and not reported:
                raise ToolchainError(
                    f"{Path(completed.args[0]).stem} failed with exit code "
                    f"{completed.returncode}: {output.strip()[-_ERROR_TAIL:]}"
                )
            findings.update(dict.fromkeys(reported))
    return list(findings)


def _run(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    """Run one checker and capture what it prints.

    Args:
        command: The command line.

    Returns:
        The finished process.
    """
    return subprocess.run(
        list(command),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _require(name: str, *, program: str | None = None) -> str:
    """Locate a checker, or explain how to install it.

    Args:
        name: The tool's name in the catalogue.
        program: A specific executable to use instead, or None.

    Returns:
        The executable's path.

    Raises:
        ToolchainError: When it is not installed.
    """
    spec = TOOLBOX[name]
    path = spec.find() if program in (None, name) else shutil.which(str(program))
    if path is None:
        raise ToolchainError(
            f"'{program or name}' is not on PATH. Install it with: {spec.install_hint()}"
        )
    return path


def _chunks(files: Sequence[Path]) -> list[list[str]]:
    """Split a file list so no command line exceeds the platform's limit.

    Args:
        files: The files.

    Returns:
        Lists of path strings; empty when there are no files.
    """
    names = [str(path) for path in files]
    return [names[i : i + _FILES_PER_COMMAND] for i in range(0, len(names), _FILES_PER_COMMAND)]


def _processors() -> int:
    """Count the processors to spread work over.

    Returns:
        The processor count, at least 1.
    """
    return os.cpu_count() or 1
