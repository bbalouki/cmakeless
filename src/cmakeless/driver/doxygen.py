"""Generates API documentation with Doxygen, without a hand-written Doxyfile."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from cmakeless.driver.sarif import Finding
from cmakeless.driver.toolbox import TOOLBOX
from cmakeless.errors import ToolchainError

DOXYFILE_NAME = "Doxyfile"

_WARNING = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+): (?P<level>warning|error): (?P<message>.+)$", re.MULTILINE
)


@dataclass(frozen=True, slots=True)
class DoxygenJob:
    """Everything one documentation run needs.

    Attributes:
        name: The project name shown on every page.
        version: The project version.
        root: The project root; a Doxyfile there refines the defaults.
        output: Where the HTML goes.
        inputs: The files and directories to document.
        main_page: A Markdown file used as the front page, or None.
        require_documentation: True to warn about undocumented code.
        settings: Extra Doxyfile settings, applied last.
    """

    name: str
    version: str
    root: Path
    output: Path
    inputs: tuple[Path, ...]
    main_page: Path | None = None
    require_documentation: bool = False
    settings: Mapping[str, str] = field(default_factory=dict)


def render_doxyfile(job: DoxygenJob, *, diagrams: bool) -> str:
    """Write the Doxyfile text for one run.

    Args:
        job: The documentation run.
        diagrams: True when Graphviz is available to draw them.

    Returns:
        The defaults, then the project's own Doxyfile, then the settings
        cmakeless must control, so each can override the one before.
    """
    inputs = [*job.inputs, *([job.main_page] if job.main_page is not None else [])]
    defaults = {
        "PROJECT_NAME": _quoted(job.name),
        "PROJECT_NUMBER": _quoted(job.version),
        "INPUT": " ".join(_quoted(path.as_posix()) for path in inputs),
        "STRIP_FROM_PATH": _quoted(job.root.as_posix()),
        # Doxygen turns undocumented-code warnings off when it extracts all.
        "EXTRACT_ALL": _yes(not job.require_documentation),
        "JAVADOC_AUTOBRIEF": "YES",
        "BUILTIN_STL_SUPPORT": "YES",
        "SOURCE_BROWSER": "YES",
        "GENERATE_TREEVIEW": "YES",
        "HAVE_DOT": _yes(diagrams),
        "QUIET": "YES",
    }
    if job.main_page is not None:
        defaults["USE_MDFILE_AS_MAINPAGE"] = _quoted(job.main_page.as_posix())
    controlled = {
        "OUTPUT_DIRECTORY": _quoted(job.output.as_posix()),
        "GENERATE_HTML": "YES",
        "HTML_OUTPUT": "html",
        "GENERATE_LATEX": "NO",
        "WARN_FORMAT": _quoted("$file:$line: $text"),
        "WARN_LOGFILE": "",
        **job.settings,
    }
    lines = [f"{key} = {value}" for key, value in defaults.items()]
    if (job.root / DOXYFILE_NAME).is_file():
        lines.append(f"@INCLUDE = {_quoted((job.root / DOXYFILE_NAME).as_posix())}")
    lines.extend(f"{key} = {value}" for key, value in controlled.items())
    return "\n".join(lines) + "\n"


def run_doxygen(job: DoxygenJob) -> tuple[Path, list[Finding]]:
    """Generate the documentation.

    Args:
        job: The documentation run.

    Returns:
        The generated front page, and Doxygen's warnings.

    Raises:
        ToolchainError: When Doxygen is missing or fails.
    """
    doxygen = TOOLBOX["doxygen"]
    program = doxygen.find()
    if program is None:
        raise ToolchainError(f"'doxygen' is not on PATH. Install it with: {doxygen.install_hint()}")
    job.output.mkdir(parents=True, exist_ok=True)
    doxyfile = job.output / DOXYFILE_NAME
    diagrams = TOOLBOX["graphviz"].find() is not None
    doxyfile.write_text(render_doxyfile(job, diagrams=diagrams), encoding="utf-8", newline="\n")
    completed = subprocess.run(
        [program, str(doxyfile)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        cwd=job.root,
    )
    front_page = job.output / "html" / "index.html"
    if completed.returncode != 0 or not front_page.is_file():
        raise ToolchainError(f"doxygen failed: {completed.stderr.strip()}")
    return front_page, parse_doxygen(completed.stderr)


def parse_doxygen(output: str) -> list[Finding]:
    """Extract located warnings from Doxygen's output.

    Args:
        output: What Doxygen wrote to its error stream.

    Returns:
        The findings, without repeats.
    """
    findings = [
        Finding(
            file=match["file"],
            line=int(match["line"]),
            column=1,
            level=match["level"],
            message=match["message"],
            check="documentation",
            tool="doxygen",
        )
        for match in _WARNING.finditer(output)
    ]
    return list(dict.fromkeys(findings))


def _quoted(value: str) -> str:
    """Quote a Doxyfile value, which may hold spaces.

    Args:
        value: The raw value.

    Returns:
        The quoted value.
    """
    escaped = value.replace('"', '\\"')
    return f'"{escaped}"'


def _yes(enabled: bool) -> str:
    """Spell a switch the way a Doxyfile does.

    Args:
        enabled: The switch.

    Returns:
        "YES" or "NO".
    """
    return "YES" if enabled else "NO"
