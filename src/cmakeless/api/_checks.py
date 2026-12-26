"""The check verb: every quality check a project opted into, behind one command."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from cmakeless.api import _context
from cmakeless.api._docs import generate_docs
from cmakeless.api._lint import (
    COMPILE_COMMANDS,
    cppcheck_findings,
    format_project,
    misformatted_files,
    print_findings,
    project_sources,
    tidy_findings,
)
from cmakeless.api._quality import fuzz_target, run_coverage
from cmakeless.api.quality import Quality
from cmakeless.driver.checkers import project_files, run_codespell
from cmakeless.driver.file_api import CMakeInfo
from cmakeless.driver.sarif import Finding
from cmakeless.driver.toolbox import TOOLBOX
from cmakeless.errors import CMakeError, CmakelessError
from cmakeless.model.nodes import SANITIZERS, ProjectModel

if TYPE_CHECKING:
    from cmakeless.api.project import Project

_OK = "ok"
_FAIL = "FAIL"
_SKIPPED = "skipped"
_SHOWN_FILES = 5

# CMAKE_TEST_LAUNCHER arrived here; older versions only have the emulator hook.
_TEST_LAUNCHER_VERSION = (3, 29)
_VALGRIND_ARGUMENTS = ("--error-exitcode=1", "--leak-check=full", "--quiet")

_TEST_REPORT = "cmakeless-tests.xml"
_NO_TESTS = "no test is declared, so no code ran; add one with project.add_test()"
_NO_FILES = "there is no file to read: the project has none, or all are excluded"

# The generators that write a compile database whenever anything is compiled.
_DATABASE_GENERATORS = ("Ninja", "Makefiles")

_LOGGED_STEP = re.compile(r"^== (?:configure|build|test): ", re.MULTILINE)

# How sanitizers and linkers introduce a problem, whatever the platform.
_FAILURE_LINE = re.compile(
    r"(\w+Sanitizer: .+|runtime error: .+|\bld\S*: (?:error: )?.+|LNK\d+: .+)"
)


@dataclass(frozen=True, slots=True)
class CheckResult:
    """How one check went.

    Attributes:
        name: The check.
        status: "ok", "FAIL", or "skipped".
        detail: One line saying what happened, and what to do about it.
    """

    name: str
    status: str
    detail: str


class _CheckFailed(Exception):
    """Raised by a check that found problems; the message is the report line."""


class _CheckSkipped(Exception):
    """Raised by a check that cannot run here; the message says why."""


class _Gate:
    """One run of the gate: the policy, and a build configured at most once."""

    def __init__(self, project: Project) -> None:
        """Bind the gate to a project.

        Args:
            project: The project being checked.
        """
        self.project = project
        self.policy = project.quality or Quality()
        self._build_dir: Path | None = None
        self._info: CMakeInfo | None = None

    @property
    def build_dir(self) -> Path:
        """The normal build tree, configured on first use."""
        if self._build_dir is None:
            prepared = self.project._prepare()
            self.project._configure(prepared.driver)
            self._info = prepared.driver.cmake_info()
            self._build_dir = prepared.build_dir
        return self._build_dir

    @property
    def info(self) -> CMakeInfo:
        """What CMake resolved, configuring first when needed."""
        _ = self.build_dir
        assert self._info is not None
        return self._info

    def report(self, findings: list[Finding], *, advice: str = "") -> str:
        """Print findings and turn them into a result.

        Args:
            findings: What a tool reported.
            advice: What to do about them.

        Returns:
            The detail line of a clean result.

        Raises:
            _CheckFailed: When there is any finding.
        """
        if findings:
            print_findings(findings, self.project.root)
            raise _CheckFailed(f"{len(findings)} finding(s){advice}")
        return "clean"


def run_check(project: Project) -> None:
    """Run every enabled check, then print one summary.

    Args:
        project: The project being checked.
    """
    options = _context.active_run_options()
    gate = _Gate(project)
    if options.fix:
        _repair(gate)
    checks = [c for c in _CHECKS if c.enabled(gate.policy) and (c.fast or not options.fast)]
    results = [_run_one(check, gate) for check in checks]
    print("\n[cmakeless] check")
    for result in results:
        print(f"  {result.name:<10} {result.status:<8} {result.detail}")
    if options.output is not None:
        document = json.dumps([asdict(result) for result in results], indent=2)
        Path(options.output).write_text(document + "\n", encoding="utf-8", newline="\n")
    skipped = sum(result.status == _SKIPPED for result in results)
    if skipped:
        print(
            f"[cmakeless] {skipped} check(s) proved nothing, for the reason beside each. "
            "'cmakeless doctor' lists missing tools."
        )
    failing = {_FAIL, _SKIPPED} if options.strict else {_FAIL}
    if any(result.status in failing for result in results):
        sys.exit(1)


def _repair(gate: _Gate) -> None:
    """Apply the fixes the tools offer, formatting last to tidy up after them.

    Args:
        gate: The current run.
    """
    fast = _context.active_run_options().fast
    if gate.policy.tidy is not False and not fast and TOOLBOX["clang-tidy"].find():
        tidy_findings(gate.project, gate.build_dir, fix=True)
    if gate.policy.format is not False and TOOLBOX["clang-format"].find():
        changed = format_project(gate.project, gate.policy)
        print(f"[cmakeless] {len(changed)} file(s) reformatted.")


@dataclass(frozen=True, slots=True)
class _Check:
    """One check the gate knows how to run.

    Attributes:
        name: The name in the report.
        enabled: Tells whether a policy asks for it.
        run: Runs it, returning the detail line of a success.
        tool: The catalogue tool it cannot run without, or None.
        fast: True when it reads sources only, with no configured build.
    """

    name: str
    enabled: Callable[[Quality], bool]
    run: Callable[[_Gate], str]
    tool: str | None = None
    fast: bool = False


def _run_one(check: _Check, gate: _Gate) -> CheckResult:
    """Run one check and turn every outcome into a result.

    Args:
        check: The check.
        gate: The current run.

    Returns:
        The result; one broken check never hides the others.
    """
    if check.tool is not None and TOOLBOX[check.tool].find() is None:
        hint = TOOLBOX[check.tool].install_hint()
        return CheckResult(check.name, _SKIPPED, f"{check.tool} is not installed: {hint}")
    try:
        return CheckResult(check.name, _OK, check.run(gate))
    except _CheckSkipped as reason:
        return CheckResult(check.name, _SKIPPED, str(reason))
    except CMakeError as error:
        return CheckResult(check.name, _FAIL, f"{_cause(error)}; see {error.log_path}")
    except (_CheckFailed, CmakelessError) as error:
        return CheckResult(check.name, _FAIL, str(error))


def _cause(error: CMakeError) -> str:
    """Summarize a failed build or test run in one line.

    Args:
        error: The failure.

    Returns:
        The first compiler error, else the first sanitizer report or linker
        error in the log, else a plain statement that the step failed.
    """
    if error.diagnostics:
        return str(error.diagnostics[0])
    if error.log_path is not None and error.log_path.is_file():
        log = error.log_path.read_text(encoding="utf-8", errors="replace")
        # The log keeps every earlier run; only the last step explains this one.
        report = _FAILURE_LINE.search(_LOGGED_STEP.split(log)[-1])
        if report is not None:
            return report[1].strip()
    return "the build or a test failed"


def _require_compiled_code(gate: _Gate) -> None:
    """Refuse to call code clean when an analyzer would have none to read.

    Args:
        gate: The current run.

    Raises:
        _CheckSkipped: When the project compiles nothing of its own.
    """
    if (gate.build_dir / COMPILE_COMMANDS).is_file():
        nothing = not project_sources(gate.project, gate.build_dir)
    else:
        # Any other generator never writes a database, which is an error of its own.
        nothing = any(name in gate.info.generator for name in _DATABASE_GENERATORS)
    if nothing:
        raise _CheckSkipped("no compiled source to analyze: headers alone, or all excluded")


def _run_tests(
    gate: _Gate,
    sanitizers: tuple[str, ...],
    *,
    build_dir: Path | None = None,
    defines: tuple[tuple[str, str], ...] = (),
) -> None:
    """Build and run the tests, insisting that at least one really ran.

    Args:
        gate: The current run.
        sanitizers: The sanitizers to build with.
        build_dir: A build tree of its own, or None for the usual one.
        defines: Settings for the configure step.

    Raises:
        _CheckSkipped: When no test ran, so a clean result would mean nothing.
    """
    with _context.sanitize_override(sanitizers):
        ran = gate.project._run_tests(
            build_dir=build_dir, defines=defines, report_name=_TEST_REPORT
        )
    if ran == 0:
        declared = _declares_tests(gate.project.freeze())
        why = "every test is empty, disabled, or skipped" if declared else _NO_TESTS
        raise _CheckSkipped(f"it builds, but {why}")


def _declares_tests(model: ProjectModel) -> bool:
    """Tell whether a project, or any project inside it, declares a test.

    Args:
        model: The frozen project.

    Returns:
        True when there is something for CTest to run.
    """
    return bool(model.tests) or any(_declares_tests(child.project) for child in model.subprojects)


def _require_tests(gate: _Gate) -> None:
    """Skip a check that only watches tests run, before building for it.

    Args:
        gate: The current run.

    Raises:
        _CheckSkipped: When no test is declared.
    """
    if not _declares_tests(gate.project.freeze()):
        raise _CheckSkipped(_NO_TESTS)


def _format(gate: _Gate) -> str:
    """Check that every file is formatted.

    Args:
        gate: The current run.

    Returns:
        The detail line.

    Raises:
        _CheckFailed: When a file is not formatted.
        _CheckSkipped: When there is no file to read.
    """
    if not project_files(gate.project.root, gate.policy.exclude):
        raise _CheckSkipped(_NO_FILES)
    names = misformatted_files(gate.project, gate.policy)
    if not names:
        return "every file is formatted"
    more = f" and {len(names) - _SHOWN_FILES} more" if len(names) > _SHOWN_FILES else ""
    listing = ", ".join(names[:_SHOWN_FILES])
    raise _CheckFailed(f"{listing}{more}; run 'cmakeless format'")


def _spelling(gate: _Gate) -> str:
    """Check the spelling in sources and Markdown at the root.

    Args:
        gate: The current run.

    Returns:
        The detail line.

    Raises:
        _CheckSkipped: When there is no file to read.
    """
    root = gate.project.root
    files = [*project_files(root, gate.policy.exclude), *sorted(root.glob("*.md"))]
    if not files:
        raise _CheckSkipped(_NO_FILES)
    return gate.report(run_codespell(files))


def _tidy(gate: _Gate) -> str:
    """Run clang-tidy.

    Args:
        gate: The current run.

    Returns:
        The detail line.
    """
    _require_compiled_code(gate)
    findings = tidy_findings(gate.project, gate.build_dir)
    return gate.report(findings, advice="; 'cmakeless check --fix' repairs what it can")


def _cppcheck(gate: _Gate) -> str:
    """Run cppcheck.

    Args:
        gate: The current run.

    Returns:
        The detail line.
    """
    _require_compiled_code(gate)
    return gate.report(cppcheck_findings(gate.project, gate.build_dir))


def _tests(gate: _Gate) -> str:
    """Build everything and run the tests under the policy's sanitizers.

    Args:
        gate: The current run.

    Returns:
        The detail line, naming any sanitizer the compiler lacks.
    """
    model = gate.project.freeze()
    wanted = tuple(sorted(set(gate.policy.sanitize)))
    supported = supported_sanitizers(gate.info)
    # An ordinary Python cannot load a sanitized extension module.
    active = tuple(name for name in wanted if name in supported and not model.python_modules)
    _run_tests(gate, active)
    detail = f"passed under {', '.join(active)}" if active else "passed"
    if model.python_modules and wanted:
        return f"{detail} (no sanitizers: Python cannot load sanitized modules)"
    missing = [name for name in wanted if name not in supported]
    return f"{detail} ({', '.join(missing)}: not supported here)" if missing else detail


def _threads(gate: _Gate) -> str:
    """Run the tests under ThreadSanitizer, which excludes the other sanitizers.

    Args:
        gate: The current run.

    Returns:
        The detail line.

    Raises:
        _CheckSkipped: When there is no test, or no ThreadSanitizer.
    """
    _require_tests(gate)
    if "thread" not in supported_sanitizers(gate.info):
        raise _CheckSkipped("this compiler has no ThreadSanitizer")
    _run_tests(gate, ("thread",))
    return "no data race found"


def _compiler_id(info: CMakeInfo) -> str:
    """Read the C++ compiler's id.

    Args:
        info: What CMake resolved.

    Returns:
        The id, or an empty string when CMake reported none.
    """
    return next((c.compiler_id for c in info.compilers if c.language == "CXX"), "")


def supported_sanitizers(info: CMakeInfo) -> frozenset[str]:
    """Tell which sanitizers the configured compiler ships.

    Args:
        info: What CMake resolved.

    Returns:
        The usable sanitizer names.
    """
    compiler = _compiler_id(info)
    if info.system_name == "Darwin":
        return SANITIZERS - {"leak"}
    if info.system_name != "Windows":
        return SANITIZERS if compiler in ("GNU", "Clang") else frozenset()
    program = Path(str(dict(info.options).get("CMAKE_CXX_COMPILER", ""))).stem.lower()
    if compiler == "MSVC" or program == "clang-cl":
        return frozenset({"address"})
    return frozenset({"address", "undefined"}) if compiler == "Clang" else frozenset()


def _memcheck(gate: _Gate) -> str:
    """Run the tests under Valgrind, in a tree without sanitizers.

    Args:
        gate: The current run.

    Returns:
        The detail line.
    """
    _require_tests(gate)
    cache = dict(gate.info.options)
    version = tuple(int(cache.get(f"CMAKE_CACHE_{part}_VERSION", 0)) for part in ("MAJOR", "MINOR"))
    hook = "TEST_LAUNCHER" if version >= _TEST_LAUNCHER_VERSION else "CROSSCOMPILING_EMULATOR"
    launcher = ";".join((TOOLBOX["valgrind"].find() or "valgrind", *_VALGRIND_ARGUMENTS))
    _run_tests(
        gate,
        (),
        build_dir=gate.project.root / "build" / "memcheck",
        defines=(("CMAKE_BUILD_TYPE", "Debug"), (f"CMAKE_{hook}", launcher)),
    )
    return "no leak or invalid access found"


def _fuzz(gate: _Gate) -> str:
    """Run every fuzz target for the policy's time budget.

    Args:
        gate: The current run.

    Returns:
        The detail line.

    Raises:
        _CheckFailed: When a fuzz target crashed.
        _CheckSkipped: When no fuzz target is declared, or the compiler ships
            no libFuzzer.
    """
    names = sorted(target.name for target in gate.project.freeze().fuzz_targets)
    if not names:
        raise _CheckSkipped("no fuzz target is declared; add one with project.add_fuzz_target()")
    if _compiler_id(gate.info) in ("GNU", "AppleClang"):
        raise _CheckSkipped("this compiler ships no libFuzzer; build with LLVM's Clang")
    crashed = [n for n in names if fuzz_target(gate.project, n, gate.policy.fuzz_seconds) != 0]
    if crashed:
        raise _CheckFailed(f"{', '.join(crashed)} crashed; inputs are in fuzz/artifacts")
    return f"{len(names)} target(s) ran {gate.policy.fuzz_seconds}s without a crash"


def _coverage(gate: _Gate) -> str:
    """Measure coverage and compare it to the policy's minimum.

    Args:
        gate: The current run.

    Returns:
        The detail line.

    Raises:
        _CheckSkipped: When there is no test, or the compiler cannot produce
            gcov data.
    """
    _require_tests(gate)
    if _compiler_id(gate.info) == "MSVC":
        raise _CheckSkipped("coverage needs GCC or Clang")
    run_coverage(gate.project)
    return f"at least {gate.policy.min_coverage}% of lines"


def _docs(gate: _Gate) -> str:
    """Generate the documentation and fail on its warnings.

    Args:
        gate: The current run.

    Returns:
        The detail line.
    """
    return gate.report(generate_docs(gate.project)[1])


# Cheapest first, so the quick answers are on screen while the slow ones run.
_CHECKS: tuple[_Check, ...] = (
    _Check("format", lambda q: q.format is not False, _format, "clang-format", fast=True),
    _Check("spelling", lambda q: q.spelling, _spelling, "codespell", fast=True),
    _Check("tidy", lambda q: q.tidy is not False, _tidy, "clang-tidy"),
    _Check("cppcheck", lambda q: q.cppcheck, _cppcheck, "cppcheck"),
    _Check("tests", lambda _q: True, _tests),
    _Check("threads", lambda q: q.threads, _threads),
    _Check("memcheck", lambda q: q.memcheck, _memcheck, "valgrind"),
    _Check("fuzz", lambda q: q.fuzz_seconds > 0, _fuzz),
    _Check("coverage", lambda q: q.min_coverage is not None, _coverage, "gcovr"),
    _Check("docs", lambda q: q.docs, _docs, "doxygen"),
)
