"""Measured runs: coverage, fuzzing, profile-guided optimization, and profiling.

Each instrumented run gets a build tree of its own (build/coverage,
build/pgo-generate, ...), so the normal build is never rebuilt or polluted.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from cmakeless.api import _context
from cmakeless.api._runs import build_options, test_options
from cmakeless.driver.cmake_driver import BuildOptions, run_program
from cmakeless.driver.file_api import CMakeInfo, TargetInfo
from cmakeless.driver.insight import (
    HeaderCost,
    StepTime,
    chrome_trace,
    header_costs,
    read_ninja_log,
)
from cmakeless.driver.profilers import record_profile, select_profiler, view_profile
from cmakeless.driver.toolbox import TOOLBOX, find_llvm_tool
from cmakeless.emitter.instrumentation import CLANG_PROFDATA_NAME, PGO_DIRECTORY_VARIABLE
from cmakeless.errors import CmakelessError, ConfigurationError

if TYPE_CHECKING:
    from cmakeless.api.project import Project, _Prepared

_TOP = 10
_OPTIMIZED_BUILD = "RelWithDebInfo"

# gcovr reports which threshold failed as a bit in its exit code.
_GCOVR_BELOW_LINE_MINIMUM = 2

_PCH_HINT_FLOOR_US = 2_000_000


@contextmanager
def _instrumented(*names: str) -> Generator[None]:
    """Switch instrumentation on for the pipeline runs inside the block.

    Args:
        *names: Instrumentation names (INSTRUMENTATIONS members).

    Yields:
        Nothing; freeze() sees the instrumentation while the block runs.
    """
    options = replace(_context.active_run_options(), instrumentation=names)
    with _context.run_options_override(options):
        yield


def run_coverage(project: Project) -> None:
    """Build an instrumented tree, run the tests, and write a coverage report.

    Args:
        project: The project being measured.

    Raises:
        CmakelessError: When coverage is below the policy's minimum.
    """
    with _instrumented("coverage"):
        prepared = project._prepare()
        prepared.driver.configure(defines=(("CMAKE_BUILD_TYPE", "Debug"),))
        prepared.driver.build(build_options())
        prepared.driver.test(test_options(), build=build_options())
        info = prepared.driver.cmake_info()
    gcovr = TOOLBOX["gcovr"].find()
    if gcovr is None:
        print(
            f"[cmakeless] Tests ran with coverage; raw data is in {prepared.build_dir}. "
            f"For HTML and Cobertura reports: {TOOLBOX['gcovr'].install_hint()}"
        )
        return
    _write_coverage_report(project, gcovr, prepared.build_dir, info)


def _write_coverage_report(project: Project, gcovr: str, build_dir: Path, info: CMakeInfo) -> None:
    """Turn raw coverage data into HTML and Cobertura reports.

    Args:
        project: The project being measured.
        gcovr: The gcovr executable.
        build_dir: The instrumented build tree.
        info: The configured build, whose compiler decides who reads the raw data.

    Raises:
        CmakelessError: When gcovr fails or coverage is below the minimum.
        ToolchainError: When Clang built the project and llvm-cov is missing.
    """
    report = build_dir / "report"
    report.mkdir(parents=True, exist_ok=True)
    command = [gcovr, "--root", str(project.root), "--object-directory", str(build_dir)]
    if _cxx_compiler_id(info) in ("Clang", "AppleClang"):
        # gcovr splits this like a shell, so spaces and backslashes need care.
        reader = Path(find_llvm_tool("llvm-cov", _cxx_compiler_path(info))).as_posix()
        command.extend(("--gcov-executable", f"{shlex.quote(reader)} gcov"))
    command.extend(("--exclude", ".*/_deps/.*", "--exclude", ".*/build/.*"))
    command.extend(("--html-details", str(report / "index.html")))
    command.extend(("--cobertura", str(report / "cobertura.xml"), "--print-summary"))
    minimum = project.quality.min_coverage if project.quality is not None else None
    if minimum is not None:
        command.extend(("--fail-under-line", str(minimum)))
    exit_code = subprocess.run(command, check=False).returncode
    if exit_code & _GCOVR_BELOW_LINE_MINIMUM and minimum is not None:
        raise CmakelessError(f"Line coverage is below the {minimum}% this project requires.")
    if exit_code != 0:
        raise CmakelessError(f"gcovr failed with exit code {exit_code}.")
    print(f"[cmakeless] Wrote {report / 'index.html'} and {report / 'cobertura.xml'}")


def _cxx_compiler_id(info: CMakeInfo) -> str:
    """Read the C++ compiler id from a CMakeInfo.

    Args:
        info: The CMakeInfo the driver read after configure.

    Returns:
        The id, or an empty string when CMake reported none.
    """
    return next((c.compiler_id for c in info.compilers if c.language == "CXX"), "")


def _cxx_compiler_path(info: CMakeInfo) -> str:
    """Read the C++ compiler's path from a CMakeInfo.

    Args:
        info: The CMakeInfo the driver read after configure.

    Returns:
        The path, or an empty string when CMake cached none.
    """
    return str(dict(info.options).get("CMAKE_CXX_COMPILER", ""))


def run_fuzz(project: Project) -> None:
    """Build one fuzz target and run it against its corpus for a fixed time.

    Args:
        project: The project that declares the fuzz target.

    Raises:
        ConfigurationError: When the subject is not a fuzz target.
    """
    options = _context.active_run_options()
    model = project.freeze()
    names = sorted(target.name for target in model.fuzz_targets)
    if options.subject not in names:
        raise ConfigurationError(
            f"'cmakeless fuzz {options.subject}' needs a target declared with "
            f"project.add_fuzz_target(); this project declares: {', '.join(names) or 'none'}."
        )
    exit_code = fuzz_target(project, options.subject, options.fuzz_seconds)
    if exit_code != 0:
        sys.exit(exit_code)


def fuzz_target(project: Project, name: str, seconds: int) -> int:
    """Build a fuzz target and run it against its corpus.

    Args:
        project: The project that declares it.
        name: The fuzz target.
        seconds: How long to run.

    Returns:
        The fuzzer's exit code; anything but 0 means it found a crash.
    """
    jobs = _context.active_run_options().jobs
    with _instrumented("fuzz"):
        prepared = project._prepare()
        # Fuzzing is a race against the clock, so the code runs optimized.
        project._configure(prepared.driver, defines=(("CMAKE_BUILD_TYPE", _OPTIMIZED_BUILD),))
    prepared.driver.build(BuildOptions(target=name, jobs=jobs, config=_OPTIMIZED_BUILD))
    corpus = project.root / "fuzz" / "corpus" / name
    artifacts = project.root / "fuzz" / "artifacts" / name
    corpus.mkdir(parents=True, exist_ok=True)
    artifacts.mkdir(parents=True, exist_ok=True)
    binary = _built_binary(prepared.driver.targets_info(), name, prepared.build_dir)
    arguments = [str(corpus), f"-max_total_time={seconds}"]
    arguments.append(f"-artifact_prefix={artifacts.as_posix()}/")
    exit_code = run_program(binary, arguments)
    if exit_code != 0:
        print(f"[cmakeless] The fuzzer found a crash; reproducers are in {artifacts}")
    return exit_code


def _built_binary(infos: tuple[TargetInfo, ...], name: str, build_dir: Path) -> Path:
    """Locate a target's built binary from the File API reply.

    Args:
        infos: TargetInfo objects.
        name: The target name.
        build_dir: The build tree the artifact paths are relative to.

    Returns:
        The binary's absolute path.

    Raises:
        ConfigurationError: When the target produced no artifact.
    """
    for info in infos:
        if info.name == name and info.artifacts:
            artifact = info.artifacts[0]
            return artifact if artifact.is_absolute() else build_dir / artifact
    raise ConfigurationError(f"Target {name!r} produced no binary in {build_dir}.")


def run_pgo(project: Project) -> None:
    """Instrument, run the training command, merge profiles, and rebuild optimized.

    Args:
        project: The project being optimized.

    Raises:
        ConfigurationError: When no training command was given.
    """
    options = _context.active_run_options()
    if options.train is None:
        raise ConfigurationError(
            "'cmakeless pgo' needs a training command, for example: "
            'cmakeless pgo --train "build/pgo-generate/app --bench"'
        )
    profiles = project.root / "build" / "pgo-profiles"
    profiles.mkdir(parents=True, exist_ok=True)
    defines = ((PGO_DIRECTORY_VARIABLE, profiles.as_posix()), ("CMAKE_BUILD_TYPE", "Release"))
    with _instrumented("pgo-generate"):
        generated = _configure_and_build(project, defines)
    environment = {**os.environ, "LLVM_PROFILE_FILE": str(profiles / "%m-%p.profraw")}
    command = _training_command(project.root, options.train)
    subprocess.run(command, check=True, cwd=project.root, env=environment)
    _merge_clang_profiles(profiles, _cxx_compiler_path(generated.driver.cmake_info()))
    with _instrumented("pgo-use"):
        optimized = _configure_and_build(project, defines)
    print(f"[cmakeless] Profile-optimized build is in {optimized.build_dir}")


def _configure_and_build(project: Project, defines: tuple[tuple[str, str], ...]) -> _Prepared:
    """Run one stage of an instrumented pipeline.

    Args:
        project: The project.
        defines: Extra cache settings for the configure step.

    Returns:
        The stage's driver and build tree.
    """
    prepared = project._prepare()
    prepared.driver.configure(defines=defines)
    prepared.driver.build(build_options())
    return prepared


def _training_command(root: Path, train: str) -> list[str]:
    """Split the training command and resolve its program.

    Windows starts neither a relative path with forward slashes nor a name
    without its suffix, so the program is looked up instead of passed through.

    Args:
        root: The project root, which relative paths start from.
        train: The command line as the user wrote it.

    Returns:
        The command, starting with the program's path.

    Raises:
        ConfigurationError: When there is no such program.
    """
    program, *arguments = shlex.split(train) or [""]
    found = shutil.which(str(root / program)) or shutil.which(program)
    if found is None:
        raise ConfigurationError(
            f"'cmakeless pgo --train' cannot find the program {program!r}. "
            f"Give its path from the project root, for example build/pgo-generate/app."
        )
    return [found, *arguments]


def _merge_clang_profiles(profiles: Path, compiler: str) -> None:
    """Merge Clang's raw profiles into the single file -fprofile-use reads.

    GCC reads its .gcda files in place, so this does nothing for GCC.

    Args:
        profiles: The profile directory.
        compiler: The C++ compiler's path.

    Raises:
        ToolchainError: When Clang profiles exist but llvm-profdata is missing.
    """
    raw = sorted(profiles.glob("*.profraw"))
    if not raw:
        return
    tool = find_llvm_tool("llvm-profdata", compiler)
    output = profiles / CLANG_PROFDATA_NAME
    subprocess.run([tool, "merge", f"-output={output}", *map(str, raw)], check=True)


def run_profile(project: Project) -> None:
    """Rebuild from scratch with timing on, then report where the time went.

    Args:
        project: The project being profiled.
    """
    with _instrumented("time-trace"):
        build_dir = project._build_dir()
        if build_dir.is_dir():
            shutil.rmtree(build_dir)
        prepared = project._prepare()
        project._configure(prepared.driver)
        prepared.driver.build(build_options())
    steps = read_ninja_log(prepared.build_dir)
    trace_path = prepared.build_dir / "trace.json"
    trace_path.write_text(json.dumps(chrome_trace(steps)), encoding="utf-8")
    _print_profile(steps, header_costs(prepared.build_dir))
    print(f"[cmakeless] Wrote {trace_path} (open it in https://ui.perfetto.dev)")


def _print_profile(steps: list[StepTime], headers: list[HeaderCost]) -> None:
    """Print the slowest steps and the most expensive headers, with advice.

    Args:
        steps: Build steps, slowest first.
        headers: Header costs, most expensive first.
    """
    if not steps:
        print("[cmakeless] No Ninja log found; profiling needs the Ninja generator.")
    else:
        print("[cmakeless] slowest build steps")
        for step in steps[:_TOP]:
            print(f"  {step.duration_ms / 1000:7.1f}s  {step.output}")
    if headers:
        print("[cmakeless] most expensive headers (Clang time traces)")
        for cost in headers[:_TOP]:
            print(f"  {cost.total_us / 1_000_000:7.1f}s  {cost.header}  ({cost.count} TUs)")
        heavy = [cost for cost in headers[:_TOP] if cost.total_us > _PCH_HINT_FLOOR_US]
        if heavy:
            print(
                "[cmakeless] hint: add the heaviest headers to target.pch, "
                "or try target.unity = True"
            )


def run_perf(project: Project) -> None:
    """Build one executable with symbols, profile a run, and show where time went.

    Args:
        project: The project that declares the executable.

    Raises:
        ConfigurationError: When no target was named.
        ToolchainError: When no profiler is installed.
    """
    options = _context.active_run_options()
    if options.target is None:
        raise ConfigurationError("'cmakeless perf' needs a target: cmakeless perf <target> -- args")
    profiler = select_profiler(options.profiler)
    prepared = project._prepare(build_dir=project.root / "build" / "perf")
    # Optimized code is what matters, and symbols are what make it readable.
    project._configure(prepared.driver, defines=(("CMAKE_BUILD_TYPE", _OPTIMIZED_BUILD),))
    prepared.driver.build(replace(build_options(), config=_OPTIMIZED_BUILD))
    binary = _built_binary(prepared.driver.targets_info(), options.target, prepared.build_dir)
    exit_code, recording = record_profile(
        profiler, binary, options.program_args, prepared.build_dir / "profiles" / options.target
    )
    print(f"[cmakeless] Recorded {recording} with {profiler.name}")
    if options.open_result or not profiler.opens_browser:
        view_profile(profiler, recording)
    elif profiler.opens_browser:
        print("[cmakeless] Add --open to view it as a flame graph.")
    if exit_code != 0:
        sys.exit(exit_code)
