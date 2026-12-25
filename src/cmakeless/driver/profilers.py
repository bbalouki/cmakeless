"""Runtime profilers: which one to use, and the command lines that drive it."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from cmakeless.driver.toolbox import TOOLBOX
from cmakeless.errors import ConfigurationError, ToolchainError


@dataclass(frozen=True, slots=True)
class Profiler:
    """One supported profiler.

    Attributes:
        name: The name accepted on the command line.
        tool: The catalogue entry that provides it.
        result: The file name its recording is saved under.
        record: The arguments that record a program, before the program.
        view: The arguments that show the recording.
        opens_browser: True when viewing starts an interactive page.
    """

    name: str
    tool: str
    result: str
    record: tuple[str, ...]
    view: tuple[str, ...]
    opens_browser: bool = False


# In order of preference. {output} stands for the recording's path.
PROFILERS: tuple[Profiler, ...] = (
    Profiler(
        name="samply",
        tool="samply",
        result="profile.json.gz",
        record=("record", "--save-only", "--output", "{output}", "--"),
        view=("load", "{output}"),
        opens_browser=True,
    ),
    Profiler(
        name="perf",
        tool="perf",
        result="perf.data",
        record=("record", "--call-graph", "dwarf", "--output", "{output}", "--"),
        view=("report", "--stdio", "--percent-limit", "1", "--input", "{output}"),
    ),
    Profiler(
        name="callgrind",
        tool="valgrind",
        result="callgrind.out",
        record=("--tool=callgrind", "--callgrind-out-file={output}"),
        view=(),
    ),
)


def select_profiler(name: str | None = None) -> Profiler:
    """Pick the requested profiler, or the best one installed.

    Args:
        name: A profiler name, or None to choose automatically.

    Returns:
        The profiler.

    Raises:
        ConfigurationError: When the name is not a supported profiler.
        ToolchainError: When it, or every profiler, is missing.
    """
    known = {profiler.name: profiler for profiler in PROFILERS}
    if name is not None and name not in known:
        raise ConfigurationError(f"Unknown profiler {name!r}. Pick one of: {', '.join(known)}.")
    candidates = PROFILERS if name is None else (known[name],)
    for profiler in candidates:
        if TOOLBOX[profiler.tool].find() is not None:
            return profiler
    options = "; ".join(
        f"{profiler.name}: {TOOLBOX[profiler.tool].install_hint()}"
        for profiler in candidates
        if name is not None or TOOLBOX[profiler.tool].install_supported()
    )
    raise ToolchainError(f"No profiler is on PATH. Install one. {options}")


def record_profile(
    profiler: Profiler, binary: Path, arguments: Sequence[str], output_dir: Path
) -> tuple[int, Path]:
    """Run a program under a profiler.

    Args:
        profiler: The profiler.
        binary: The program to measure.
        arguments: The program's arguments.
        output_dir: Where the recording is saved.

    Returns:
        The exit code, and the recording's path.

    Raises:
        ToolchainError: When the profiler produced no recording.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / profiler.result
    output.unlink(missing_ok=True)
    command = [*_command(profiler, profiler.record, output), str(binary), *arguments]
    sys.stdout.flush()
    exit_code = subprocess.run(command, check=False).returncode
    if not output.is_file():
        raise ToolchainError(
            f"{profiler.name} exited with code {exit_code} and recorded nothing. "
            f"Profilers often need extra permission; its message above says which."
        )
    return exit_code, output


def view_profile(profiler: Profiler, output: Path) -> None:
    """Show a recording with the profiler's own viewer.

    Args:
        profiler: The profiler that made the recording.
        output: The recording.
    """
    if profiler.view:
        subprocess.run(_command(profiler, profiler.view, output), check=False)


def _command(profiler: Profiler, arguments: Sequence[str], output: Path) -> list[str]:
    """Assemble a profiler command line.

    Args:
        profiler: The profiler.
        arguments: Its arguments, with {output} placeholders.
        output: The recording's path.

    Returns:
        The command line.

    Raises:
        ToolchainError: When the profiler is not installed.
    """
    program = TOOLBOX[profiler.tool].find()
    if program is None:
        raise ToolchainError(f"'{profiler.tool}' is not on PATH.")
    return [program, *(argument.replace("{output}", str(output)) for argument in arguments)]
