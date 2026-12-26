"""The quality policy and the verbs that enforce it."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cmakeless import ConfigurationError, Quality, Rules, load_project
from cmakeless.api._checks import supported_sanitizers
from cmakeless.cli import main
from cmakeless.driver.file_api import CMakeInfo, CompilerInfo
from cmakeless.tools.templates import TEMPLATES

FakeTool = Callable[[str, str], None]

requires_cmake = pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not on PATH")
requires_ninja = pytest.mark.skipif(shutil.which("ninja") is None, reason="ninja is not on PATH")
requires_clang_tools = pytest.mark.skipif(
    shutil.which("clang-tidy") is None or shutil.which("clang-format") is None,
    reason="clang-tidy and clang-format are not on PATH",
)

# Static analysis reads only this file, so a stand-in tool can point at it.
REPORTS_MAIN = "print('src/main.cpp:1:1: {severity}: planted problem [{check}]'{stream})\n"


@pytest.fixture
def project(project_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[str], Path]:
    """Write a one-file project with the given quality argument, and enter it."""

    def write(quality: str) -> Path:
        """Create the description."""
        (project_dir / "cmakelessfile.py").write_text(
            "from cmakeless import Project, Quality, Rules\n"
            f'project = Project("demo", quality={quality})\n'
            'project.add_executable("demo", sources=["src/main.cpp"])\n'
            "project.build()\n",
            encoding="utf-8",
        )
        monkeypatch.chdir(project_dir)
        return project_dir

    return write


def check(directory: Path, *arguments: str) -> tuple[int, dict[str, dict[str, str]]]:
    """Run 'cmakeless check' and read its JSON summary by check name."""
    summary = directory / "summary.json"
    exit_code = main(["check", "--output", str(summary), *arguments])
    results = json.loads(summary.read_text(encoding="utf-8"))
    return exit_code, {result["name"]: result for result in results}


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ({"sanitize": ["memory"]}, "does not know memory"),
        ({"sanitize": "address"}, "takes a list"),
        ({"exclude": "vendor"}, "takes a list"),
        ({"fuzz_seconds": -1}, "negative"),
        ({"min_coverage": 101}, "percentage"),
    ],
)
def test_impossible_policies_are_rejected_where_they_are_written(
    settings: dict[str, Any], message: str
) -> None:
    """A mistake fails on its own line, not halfway through a build."""
    with pytest.raises(ConfigurationError, match=message):
        Quality(**settings)


def test_strict_turns_on_every_switch() -> None:
    """Nothing is left off, so 'strict' keeps meaning everything."""
    policy = Quality.strict(min_coverage=80)
    switches = ("format", "tidy", "cppcheck", "spelling", "threads", "memcheck", "docs")
    assert all(getattr(policy, name) is True for name in switches)
    assert policy.fuzz_seconds > 0


@pytest.mark.parametrize(
    ("system", "compiler_id", "path", "expected"),
    [
        ("Linux", "GNU", "/usr/bin/g++", {"address", "undefined", "thread", "leak"}),
        ("Darwin", "AppleClang", "/usr/bin/c++", {"address", "undefined", "thread"}),
        ("Windows", "MSVC", "C:/VS/cl.exe", {"address"}),
        ("Windows", "Clang", "C:/LLVM/clang-cl.exe", {"address"}),
        ("Windows", "Clang", "C:/LLVM/clang++.exe", {"address", "undefined"}),
        ("Windows", "GNU", "C:/mingw/g++.exe", set()),
        ("Linux", "Unknown", "/opt/cc", set()),
    ],
)
def test_each_compiler_gets_only_the_sanitizers_it_ships(
    system: str, compiler_id: str, path: str, expected: set[str]
) -> None:
    """An unsupported sanitizer would fail the build rather than find bugs."""
    info = CMakeInfo(
        generator="Ninja",
        multi_config=False,
        system_name=system,
        system_processor="x86_64",
        compilers=(CompilerInfo("CXX", compiler_id),),
        options=(("CMAKE_CXX_COMPILER", path),),
    )
    assert supported_sanitizers(info) == expected


def test_a_missing_tool_is_reported_and_only_strict_fails(
    project: Callable[[str], Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Skipped is never shown as passed, and CI can refuse it."""
    directory = project("Quality()")
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setattr("cmakeless.cli.expose_bundled_tools", lambda: None)
    monkeypatch.setenv("PATH", str(empty))
    exit_code, results = check(directory, "--fast")
    assert exit_code == 0
    assert results["format"]["status"] == "skipped"
    assert "pip install" in results["format"]["detail"]
    assert check(directory, "--fast", "--strict")[0] == 1


def test_fast_runs_only_the_checks_that_need_no_build(
    project: Callable[[str], Path], fake_tool: FakeTool
) -> None:
    """A git hook must not configure anything."""
    fake_tool("clang-format", "")
    fake_tool("codespell", "")
    directory = project("Quality.strict()")
    exit_code, results = check(directory, "--fast", "--strict")
    assert (exit_code, sorted(results)) == (0, ["format", "spelling"])
    assert not (directory / "build").exists()


@requires_cmake
@requires_ninja
def test_each_analyzer_fails_the_gate_without_hiding_the_others(
    project: Callable[[str], Path], fake_tool: FakeTool, capsys: pytest.CaptureFixture[str]
) -> None:
    """One run reports every problem, whichever tool found it."""
    fake_tool("clang-format", "")
    fake_tool("clang-tidy", REPORTS_MAIN.format(severity="warning", check="a-b", stream=""))
    stream = ", file=__import__('sys').stderr"
    fake_tool("cppcheck", REPORTS_MAIN.format(severity="error", check="c", stream=stream))
    exit_code, results = check(project("Quality(sanitize=[])"))
    statuses = {name: result["status"] for name, result in results.items()}
    assert exit_code == 1
    assert statuses == {"format": "ok", "tidy": "FAIL", "cppcheck": "FAIL", "tests": "skipped"}
    assert "no test is declared" in results["tests"]["detail"]
    out = capsys.readouterr().out
    assert "src/main.cpp:1:1: warning: planted problem [a-b]" in out
    assert "src/main.cpp:1:1: error: planted problem [c]" in out


@requires_cmake
@requires_ninja
@requires_clang_tools
def test_real_tools_find_a_real_bug_with_no_configuration_files(
    project: Callable[[str], Path],
) -> None:
    """A use after move is caught, and --fix repairs the layout alongside."""
    directory = project("Quality(cppcheck=False, sanitize=[])")
    source = directory / "src" / "main.cpp"
    source.write_text(
        "#include <string>\n#include <utility>\n"
        'int main() {   std::string a = "x"; std::string b = std::move(a);\n'
        "return static_cast<int>(a.size() + b.size()); }\n",
        encoding="utf-8",
    )
    exit_code, results = check(directory)
    assert exit_code == 1
    assert "src/main.cpp" in results["format"]["detail"]
    assert results["tidy"]["status"] == "FAIL"
    _, repaired = check(directory, "--fix")
    assert repaired["format"]["status"] == "ok"
    assert repaired["tidy"]["status"] == "FAIL"


@requires_cmake
@requires_ninja
def test_checks_that_watch_tests_prove_nothing_without_any(
    project: Callable[[str], Path], fake_tool: FakeTool
) -> None:
    """Clean code and untested code must not look the same, and CI can tell them apart."""
    fake_tool("valgrind", "")
    fake_tool("gcovr", "")
    directory = project(
        "Quality(format=False, tidy=False, cppcheck=False, "
        "threads=True, memcheck=True, fuzz_seconds=1, min_coverage=1)"
    )
    exit_code, results = check(directory)
    assert exit_code == 0
    assert sorted(results) == ["coverage", "fuzz", "memcheck", "tests", "threads"]
    assert {result["status"] for result in results.values()} == {"skipped"}
    assert "project.add_test()" in results["tests"]["detail"]
    assert "project.add_fuzz_target()" in results["fuzz"]["detail"]
    assert check(directory, "--strict")[0] == 1


@requires_cmake
@requires_ninja
@pytest.mark.parametrize("disabled", [True, False])
def test_only_a_test_that_really_ran_counts(disabled: bool, project: Callable[[str], Path]) -> None:
    """A declared test that CTest never starts is not a passing test."""
    directory = project("Quality(format=False, tidy=False, cppcheck=False, sanitize=[])")
    # Deferred, because the raw file is included before the test exists.
    guard = "cmake_language(DEFER CALL set_tests_properties unit PROPERTIES DISABLED TRUE)\n"
    (directory / "extra.cmake").write_text(guard if disabled else "", encoding="utf-8")
    write_test_program(
        directory, "int main() { return 0; }\n", 'project.raw_cmake_file("extra.cmake")\n'
    )
    exit_code, results = check(directory, "--strict")
    assert results["tests"]["status"] == ("skipped" if disabled else "ok")
    assert exit_code == int(disabled)
    if disabled:
        assert "empty, disabled, or skipped" in results["tests"]["detail"]


@requires_cmake
@requires_ninja
def test_code_that_no_tool_read_is_not_called_clean(
    project: Callable[[str], Path], fake_tool: FakeTool
) -> None:
    """Excluding everything leaves the source checks with nothing to vouch for."""
    for tool in ("clang-format", "clang-tidy", "cppcheck", "codespell"):
        fake_tool(tool, "")
    _, results = check(project('Quality(spelling=True, exclude=["src/"])'))
    assert {results[name]["status"] for name in ("format", "spelling", "tidy", "cppcheck")} == {
        "skipped"
    }


@requires_cmake
@requires_ninja
def test_a_header_only_library_is_skipped_rather_than_failed(
    project: Callable[[str], Path], fake_tool: FakeTool
) -> None:
    """No compile database is expected when nothing is compiled."""
    fake_tool("clang-tidy", "")
    directory = project("Quality(format=False, cppcheck=False)")
    (directory / "include").mkdir(exist_ok=True)
    (directory / "include" / "demo.hpp").write_text("#pragma once\n", encoding="utf-8")
    (directory / "cmakelessfile.py").write_text(
        "from cmakeless import Project, Quality\n"
        'project = Project("demo", quality=Quality(format=False, cppcheck=False))\n'
        'project.add_library("demo", sources=[], public_headers="include/", kind="header_only")\n'
        "project.build()\n",
        encoding="utf-8",
    )
    _, results = check(directory)
    assert results["tidy"]["status"] == "skipped"
    assert "headers alone" in results["tidy"]["detail"]


@pytest.mark.parametrize("template", sorted(TEMPLATES))
def test_every_scaffold_declares_a_test(
    template: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its own CI runs the strict gate, which refuses a project without tests."""
    monkeypatch.chdir(tmp_path)
    assert main(["init", "--template", template, "--name", "demo"]) == 0
    view = load_project(tmp_path / "cmakelessfile.py")
    assert any(view.target(name).kind == "test" for name in view.target_names)


@pytest.mark.parametrize("template", sorted(TEMPLATES))
def test_every_scaffold_is_is_already_formatted(
    template: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new project's first check must not complain about code it did not write."""
    if shutil.which("clang-format") is None:
        pytest.skip("clang-format is not on PATH")
    monkeypatch.chdir(tmp_path)
    assert main(["init", "--template", template, "--name", "demo"]) == 0
    assert main(["format", "--check"]) == 0


def test_format_check_fails_until_the_files_are_formatted(
    project: Callable[[str], Path], capsys: pytest.CaptureFixture[str]
) -> None:
    """'format --check' is the read-only half of 'format'."""
    if shutil.which("clang-format") is None:
        pytest.skip("clang-format is not on PATH")
    directory = project('Quality(format="google")')
    (directory / "src" / "main.cpp").write_text("int   main(){return 0;}\n", encoding="utf-8")
    assert main(["format", "--check"]) == 1
    assert "would format src/main.cpp" in capsys.readouterr().out
    assert main(["format"]) == 0
    assert main(["format", "--check"]) == 0


@requires_cmake
def test_lint_refuses_to_call_unread_code_clean(
    project: Callable[[str], Path], fake_tool: FakeTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without a compile database there is nothing to analyze, so it is an error."""
    fake_tool("clang-tidy", "")
    project("Quality(cppcheck=False)")
    monkeypatch.setattr("cmakeless.api._lint.COMPILE_COMMANDS", "not-written.json")
    assert main(["lint"]) == 1


@pytest.mark.parametrize(
    ("quality", "expected"),
    [
        ("Quality(tidy=Rules.cert())", "-checks=-*,cert-*"),
        ("Quality()", "bugprone-*"),
        ("None", "bugprone-*"),
    ],
)
@requires_cmake
@requires_ninja
def test_the_policy_chooses_the_clang_tidy_checks(
    quality: str,
    expected: str,
    project: Callable[[str], Path],
    fake_tool: FakeTool,
) -> None:
    """Rules win; otherwise the recommended set applies with no config file."""
    directory = project(quality)
    log = directory / "arguments.txt"
    fake_tool("clang-tidy", f"import sys\nopen({str(log)!r}, 'w').write(' '.join(sys.argv))\n")
    fake_tool("cppcheck", "")
    assert main(["lint"]) == 0
    assert expected in log.read_text(encoding="utf-8")
    log.unlink()
    (directory / ".clang-tidy").write_text("Checks: '-*'\n", encoding="utf-8")
    assert main(["lint"]) == 0
    assert ("-checks" in log.read_text(encoding="utf-8")) is ("Rules" in quality)


def test_recommended_rules_leave_pragma_once_alone() -> None:
    """The default set must not fight the headers most projects write."""
    assert "-portability-avoid-pragma-once" in Rules.recommended().checks


@requires_cmake
def test_docs_can_name_inputs_and_rejects_missing_ones(
    project: Callable[[str], Path], capsys: pytest.CaptureFixture[str]
) -> None:
    """A typo in inputs= is a clear error before Doxygen starts."""
    directory = project("None")
    script = directory / "cmakelessfile.py"
    text = script.read_text(encoding="utf-8")
    script.write_text(
        text.replace("project.build()", 'project.docs(inputs=["nope"])\nproject.build()'),
        encoding="utf-8",
    )
    assert main(["docs"]) == 1
    assert "nope" in capsys.readouterr().err


@requires_cmake
def test_perf_builds_and_profiles_the_named_target(
    project: Callable[[str], Path], fake_tool: FakeTool, capsys: pytest.CaptureFixture[str]
) -> None:
    """The recording is saved under the build tree, with the program's arguments."""
    fake_tool(
        "samply",
        "import sys\na = sys.argv[1:]\nopen(a[a.index('--output') + 1], 'w').write(' '.join(a))\n",
    )
    directory = project("None")
    assert main(["perf", "demo", "--", "--rounds", "2"]) == 0
    recording = directory / "build" / "perf" / "profiles" / "demo" / "profile.json.gz"
    assert recording.read_text(encoding="utf-8").endswith("--rounds 2")
    assert "--open" in capsys.readouterr().out


def write_test_program(directory: Path, body: str, extra: str = "") -> None:
    """Add one framework-free test to the project's description."""
    (directory / "src" / "test.cpp").write_text(body, encoding="utf-8")
    script = directory / "cmakelessfile.py"
    declaration = 'project.add_test("unit", sources=["src/test.cpp"], framework="none")\n'
    text = script.read_text(encoding="utf-8")
    script.write_text(
        text.replace("project.build()", f"{declaration}{extra}project.build()"), encoding="utf-8"
    )


@requires_cmake
@requires_ninja
def test_pgo_trains_with_a_path_relative_to_the_project(
    project: Callable[[str], Path], capfd: pytest.CaptureFixture[str]
) -> None:
    """The documented command works everywhere, and a wrong one is explained."""
    project("None")
    assert main(["pgo", "--train", "build/pgo-generate/demo"]) == 0
    assert "Profile-optimized build is in" in capfd.readouterr().out
    assert main(["pgo", "--train", "build/pgo-generate/typo"]) != 0
    assert "cannot find the program" in capfd.readouterr().err


@requires_cmake
@requires_ninja
@pytest.mark.parametrize(("exit_code", "status"), [(0, "ok"), (1, "FAIL")])
def test_memcheck_runs_every_test_through_valgrind(
    exit_code: int, status: str, project: Callable[[str], Path], fake_tool: FakeTool
) -> None:
    """Valgrind's verdict decides, because it wraps the test program itself."""
    directory = project(
        "Quality(format=False, tidy=False, cppcheck=False, sanitize=[], memcheck=True)"
    )
    log = directory / "valgrind.txt"
    fake_tool(
        "valgrind",
        f"import sys\nopen({str(log)!r}, 'w').write(' '.join(sys.argv))\nsys.exit({exit_code})\n",
    )
    write_test_program(directory, "auto main() -> int { return 0; }\n")
    _, results = check(directory)
    assert results["tests"]["status"] == "ok"
    assert results["memcheck"]["status"] == status
    assert "--leak-check=full" in log.read_text(encoding="utf-8")


@requires_cmake
@requires_ninja
@pytest.mark.parametrize(("exit_code", "status"), [(0, "ok"), (2, "FAIL")])
def test_low_coverage_fails_the_gate(
    exit_code: int, status: str, project: Callable[[str], Path], fake_tool: FakeTool
) -> None:
    """gcovr enforces the minimum; its threshold exit code becomes a plain sentence."""
    directory = project("Quality(format=False, tidy=False, cppcheck=False, min_coverage=80)")
    fake_tool(
        "gcovr",
        "import sys\n"
        "assert sys.argv[sys.argv.index('--fail-under-line') + 1] == '80'\n"
        f"sys.exit({exit_code})\n",
    )
    write_test_program(directory, "auto main() -> int { return 0; }\n")
    _, results = check(directory)
    if results["coverage"]["status"] == "skipped":
        pytest.skip(results["coverage"]["detail"])
    assert results["coverage"]["status"] == status
    assert "80%" in results["coverage"]["detail"]


@requires_cmake
@requires_ninja
def test_undefined_behavior_fails_the_tests_and_names_itself(
    project: Callable[[str], Path],
) -> None:
    """The sanitizer only prints by default, so a passing exit code proves nothing."""
    directory = project("Quality(format=False, tidy=False, cppcheck=False)")
    write_test_program(
        directory,
        "#include <climits>\n"
        "auto main(int argc, char**) -> int { int big = INT_MAX; big += argc; return 0; }\n",
    )
    _, results = check(directory)
    if "undefined: not supported" in results["tests"]["detail"]:
        pytest.skip(results["tests"]["detail"])
    assert results["tests"]["status"] == "FAIL"
    assert "signed integer overflow" in results["tests"]["detail"]


@requires_cmake
@requires_ninja
def test_fuzz_targets_run_for_the_policys_time(project: Callable[[str], Path]) -> None:
    """A planted crash is found, or the report says why fuzzing cannot run here."""
    directory = project(
        "Quality(format=False, tidy=False, cppcheck=False, sanitize=[], fuzz_seconds=20)"
    )
    (directory / "src" / "fuzz.cpp").write_text(
        "#include <cstddef>\n#include <cstdint>\n#include <cstdlib>\n"
        'extern "C" int LLVMFuzzerTestOneInput(const std::uint8_t* data, std::size_t size) {\n'
        "  if (size > 0 && data[0] == 'x') { std::abort(); }\n  return 0;\n}\n",
        encoding="utf-8",
    )
    script = directory / "cmakelessfile.py"
    text = script.read_text(encoding="utf-8")
    declaration = 'project.add_fuzz_target("fuzz_x", sources=["src/fuzz.cpp"])\n'
    script.write_text(
        text.replace("project.build()", f"{declaration}project.build()"), encoding="utf-8"
    )
    _, results = check(directory)
    if "libFuzzer" in results["fuzz"]["detail"]:
        pytest.skip(results["fuzz"]["detail"])
    assert results["fuzz"]["status"] == "FAIL"


def test_doctor_prints_json_for_scripts(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A script can read the install command of every missing tool."""
    monkeypatch.setattr("cmakeless.driver.doctor._check_network", lambda: _network())
    main(["doctor", "--json"])
    checks = {check["name"]: check for check in json.loads(capsys.readouterr().out)}
    assert checks["clang-tidy"]["group"] == "code quality"
    assert all(c["install"] and c["unlocks"] for c in checks.values() if _missing_tool(c))


def _network() -> object:
    """A reachable network, without using one."""
    from cmakeless.driver.doctor import DoctorCheck

    return DoctorCheck(name="network", ok=True, required=False, detail="reached")


def _missing_tool(check: dict[str, object]) -> bool:
    """Tell whether a doctor entry is a tool that is not installed."""
    return check["ok"] is False and check["name"] != "modules"
