---
name: cmakeless
description: Set up, build, test, check, and ship C and C++ projects with CMakeless, one Python file (cmakelessfile.py) instead of hand-written CMake plus scripts for clang-format, clang-tidy, cppcheck, sanitizers, fuzzing, coverage, and Doxygen. Use when creating a new C++ project, adding targets, tests, or dependencies to a project that has a cmakelessfile.py, converting a CMake project, or when asked to make C++ code safer.
---

# CMakeless

CMakeless describes a C++ project in `cmakelessfile.py` and drives the whole
toolchain from it. CMake does the building; `CMakeLists.txt` is generated.

## Learn more than this page

This page covers the common path, not everything CMakeless can do. Before you
say something is impossible, reach for raw CMake, or guess an argument, look it
up in the source that answers the question:

| Question                                                                       | Where to look                                                                                                                                                                |
| ------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| What can it do, with an example of each feature?                               | [FEATURES.md](https://raw.githubusercontent.com/bbalouki/cmakeless/main/docs/FEATURES.md)                                                                                    |
| How do the checks, `doctor`, docs, and profiling work, and on which platforms? | [toolchain.md](https://raw.githubusercontent.com/bbalouki/cmakeless/main/docs/toolchain.md)                                                                                  |
| How do I do a specific task?                                                   | [cookbook.md](https://raw.githubusercontent.com/bbalouki/cmakeless/main/docs/cookbook.md)                                                                                    |
| What does a complete, working project look like?                               | [examples/](https://github.com/bbalouki/cmakeless/tree/main/examples), indexed in its [README](https://raw.githubusercontent.com/bbalouki/cmakeless/main/examples/README.md) |
| How is it built, and why does it behave this way?                              | [ARCHITECTURE.md](https://raw.githubusercontent.com/bbalouki/cmakeless/main/docs/ARCHITECTURE.md)                                                                            |
| How do I move from hand-written CMake?                                         | [migration.md](https://raw.githubusercontent.com/bbalouki/cmakeless/main/docs/migration.md)                                                                                  |
| How do I test the build description itself?                                    | [testing.md](https://raw.githubusercontent.com/bbalouki/cmakeless/main/docs/testing.md)                                                                                      |
| What changed between versions?                                                 | [CHANGELOG.md](https://raw.githubusercontent.com/bbalouki/cmakeless/main/CHANGELOG.md)                                                                                       |
| Is this a known problem?                                                       | [Issues](https://github.com/bbalouki/cmakeless/issues)                                                                                                                       |

The source is at <https://github.com/bbalouki/cmakeless>, and the rendered
documentation, API reference included, at <https://bbalouki.github.io/cmakeless/>.

Those pages describe the newest version. The installed one is the authority on
this machine, it is plain typed Python with a docstring on every function, and
reading it needs no network:

```bash
$ cmakeless --version
$ cmakeless <verb> --help
$ python -c "import cmakeless; help(cmakeless.Project.add_library)"
$ python -c "import cmakeless; print(cmakeless.__path__[0])"
```

Everything public is exported from `cmakeless`; `api/project.py` in that folder
is the place to start reading. To see what a description really produces, run
`cmakeless explain <target>` or read the generated `CMakeLists.txt`.

## Rules

- Edit `cmakelessfile.py`. Never edit the generated `CMakeLists.txt` or
  `CMakePresets.json`, and never write a CMake script next to them.
- Keep `project.build()` as the last line of the file.
- Do not add a `.clang-format`, `.clang-tidy`, or `Doxyfile` just to turn a tool
  on. Defaults are built in; a file is only for changing them.
- Commit `cmakeless.lock`. Ignore `build/`.
- Finish every change by running `cmakeless check`. Report any check it lists as
  `skipped`: it did not run, so it proves nothing.
- Give every project a test that calls its code. Sanitizers see only code that
  runs, so without tests the `tests` check is `skipped` and `--strict` fails.
- Do not silence a finding to make a check pass. Fix the code, or say why the
  finding is wrong and use a narrow `// NOLINT(check-name)`.

## Follow a C++ guideline

Use the project's own guideline when it has one: look for `CONTRIBUTING.md`, a
style guide, agent instructions, `.clang-format`, and `.clang-tidy`, and match
the code already there. When there is none, this one is an optional default,
written for projects driven by CMakeless:
[BEST_PRACTICES.md](https://raw.githubusercontent.com/bbalouki/LearnCpp/main/BEST_PRACTICES.md).
It covers naming, ownership, error handling, concurrency, testing, and tooling.
What the user asks for always comes first.

## Start a project

```bash
$ cmakeless doctor          # what is installed, what is missing, how to get it
$ cmakeless init --template app --name myapp
$ cmakeless build
$ cmakeless check
```

Templates: `app`, `library`, `game`, `embedded`, `python-ext`, `low-latency`.
Ask before installing missing tools; `cmakeless doctor --json` gives the exact
command for this machine. `pip install "cmakeless[tools]"` covers clang-format,
clang-tidy, codespell, gcovr, and Ninja.

## Describe the project

```python
from cmakeless import Project, Quality

project = Project(
    "myapp",
    version="0.1.0",
    cpp_std=20,
    warnings="strict",
    quality=Quality(),
)

core = project.add_library("core", sources=["src/core/*.cpp"], public_headers="include/")
core.depends("fmt/10.2.1")

app = project.add_executable("myapp", sources=["src/main.cpp"])
app.link(core)

tests = project.add_test("core_tests", sources=["tests/*.cpp"])
tests.link(core)

project.build()
```

- Tests use GoogleTest by default; pass `framework="catch2"`, `"doctest"`, or
  `"none"` to change that. The framework is downloaded and linked for you.
- `cmakeless search <name>` finds packages that `depends()` knows.
- Fuzz a parser with `project.add_fuzz_target("fuzz_parse", sources=[...])`; the
  source defines `LLVMFuzzerTestOneInput`.
- Named configurations: `project.add_preset(Preset("release", optimize="release", lto=True))`.
- Harden a release with `profile=Profile.hardened()`.

## Choose the checks

`Quality()` turns on clang-format, clang-tidy, cppcheck, and tests under
AddressSanitizer and UndefinedBehaviorSanitizer. Each is a switch:

| Setting                             | Effect                                                  |
| ----------------------------------- | ------------------------------------------------------- |
| `format=False` or `format="google"` | Skip formatting, or use a named style                   |
| `tidy=Rules.core_guidelines()`      | Choose the clang-tidy rule set                          |
| `cppcheck=False`                    | Skip cppcheck                                           |
| `spelling=True`                     | Find misspelled words                                   |
| `sanitize=["address"]`              | Choose the sanitizers                                   |
| `threads=True`                      | Test again under ThreadSanitizer; use for threaded code |
| `memcheck=True`                     | Test again under Valgrind (Linux)                       |
| `fuzz_seconds=30`                   | Run every fuzz target                                   |
| `min_coverage=80`                   | Require line coverage                                   |
| `docs=True`                         | Fail on Doxygen warnings                                |
| `exclude=["legacy/"]`               | Leave files out of source checks                        |

`Quality.strict()` turns everything on.

## Commands

| Goal                       | Command                                                            |
| -------------------------- | ------------------------------------------------------------------ |
| Build, test, run           | `cmakeless build`, `cmakeless test`, `cmakeless run myapp -- args` |
| Check everything           | `cmakeless check`                                                  |
| Repair, then check         | `cmakeless check --fix`                                            |
| Fail CI on a skipped check | `cmakeless check --strict`                                         |
| Format                     | `cmakeless format`, `cmakeless format --check`                     |
| Static analysis            | `cmakeless lint`, `cmakeless lint --report sarif -o lint.sarif`    |
| API documentation          | `cmakeless docs --open`                                            |
| Profile a run              | `cmakeless perf myapp -- args`                                     |
| Profile the build          | `cmakeless profile`                                                |
| Coverage                   | `cmakeless coverage`                                               |
| Check before each commit   | `cmakeless hook`                                                   |
| See the CMake for a target | `cmakeless explain myapp`                                          |
| Convert a CMake project    | `cmakeless import --check`                                         |

## When something fails

1. Read the first error; the path of the full log is printed with it.
2. A sanitizer report names the bug and the line. Fix the cause, not the test.
3. "is not on PATH" means a tool is missing: run `cmakeless doctor`.
4. On Windows with Visual Studio's compiler, use a developer prompt.
5. For anything CMakeless has no option for, `project.raw_cmake_file("extra.cmake")`
   includes hand-written CMake. Treat it as a last resort.
