"""The toolchain verbs: check, format, docs, perf, hook, skill.

Importing this module registers every verb on the shared Typer app.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from cmakeless._cli.common import (
    FileOption,
    GeneratorOption,
    JobsOption,
    OfflineOption,
    app,
    run_script_verb,
)
from cmakeless._constants import BUILD_SCRIPT_NAME
from cmakeless.api import _context
from cmakeless.tools.hook import install_hook
from cmakeless.tools.skill import SKILL_DIRECTORIES, install_skill

COMMANDS = ("check", "format", "docs", "perf", "hook", "skill")

OpenOption = Annotated[bool, typer.Option("--open", help="open the result when it is ready")]


@app.command()
def check(
    file: FileOption = BUILD_SCRIPT_NAME,
    generator: GeneratorOption = None,
    jobs: JobsOption = None,
    offline: OfflineOption = False,
    fix: Annotated[
        bool, typer.Option("--fix", help="apply clang-tidy and clang-format fixes first")
    ] = False,
    fast: Annotated[
        bool, typer.Option("--fast", help="only the checks that need no build, for git hooks")
    ] = False,
    strict: Annotated[
        bool,
        typer.Option("--strict", help="fail when a check is skipped (no tool, no tests), for CI"),
    ] = False,
    output: Annotated[
        str | None, typer.Option("--output", "-o", help="also write the summary as JSON here")
    ] = None,
) -> None:
    """Run every check the project opted into: format, lint, tests under sanitizers."""
    options = _context.RunOptions(jobs=jobs, fix=fix, fast=fast, strict=strict, output=output)
    run_script_verb("check", file=file, options=options, generator=generator, offline=offline)


@app.command("format")
def format_sources(
    file: FileOption = BUILD_SCRIPT_NAME,
    check_only: Annotated[
        bool, typer.Option("--check", help="report instead of rewriting; exit 1 on any change")
    ] = False,
) -> None:
    """Format every source and header with clang-format; no config file needed."""
    run_script_verb("format", file=file, options=_context.RunOptions(check=check_only))


@app.command()
def docs(file: FileOption = BUILD_SCRIPT_NAME, open_result: OpenOption = False) -> None:
    """Generate API documentation with Doxygen; no Doxyfile needed."""
    run_script_verb("docs", file=file, options=_context.RunOptions(open_result=open_result))


@app.command(context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def perf(
    ctx: typer.Context,
    target: Annotated[str, typer.Argument(help="the executable to profile")],
    file: FileOption = BUILD_SCRIPT_NAME,
    jobs: JobsOption = None,
    tool: Annotated[
        str | None,
        typer.Option("--tool", help="samply, perf, or callgrind (default: the first installed)"),
    ] = None,
    open_result: OpenOption = False,
) -> None:
    """Profile an executable's run; arguments after '--' go to the program."""
    options = _context.RunOptions(
        target=target,
        jobs=jobs,
        program_args=tuple(ctx.args),
        profiler=tool,
        open_result=open_result,
    )
    run_script_verb("perf", file=file, options=options)


@app.command()
def hook() -> None:
    """Install a git pre-commit hook that runs 'cmakeless check --fast'."""
    typer.echo(f"[cmakeless] Installed {install_hook(Path.cwd())}")


@app.command()
def skill(
    agent: Annotated[
        str, typer.Option("--agent", help=f"which convention: {', '.join(SKILL_DIRECTORIES)}")
    ] = "agents",
    directory: Annotated[
        str | None, typer.Option("--directory", "-d", help="any other skills directory")
    ] = None,
    user: Annotated[
        bool, typer.Option("--user", help="install for every project, in your home directory")
    ] = False,
) -> None:
    """Install the cmakeless skill, which teaches a coding assistant to use it."""
    base = Path.home() if user else Path.cwd()
    target = Path(directory) if directory is not None else None
    typer.echo(f"[cmakeless] Installed {install_skill(base, agent=agent, directory=target)}")
