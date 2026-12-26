# `CMakeless`

[![Lint](https://github.com/bbalouki/cmakeless/actions/workflows/lint.yml/badge.svg)](https://github.com/bbalouki/cmakeless/actions/workflows/lint.yml)
[![Tests](https://github.com/bbalouki/cmakeless/actions/workflows/tests.yml/badge.svg)](https://github.com/bbalouki/cmakeless/actions/workflows/tests.yml)
[![Docs](https://github.com/bbalouki/cmakeless/actions/workflows/docs.yml/badge.svg)](https://github.com/bbalouki/cmakeless/actions/workflows/docs.yml)
[![Security](https://github.com/bbalouki/cmakeless/actions/workflows/security.yml/badge.svg)](https://github.com/bbalouki/cmakeless/actions/workflows/security.yml)
[![CodeFactor](https://www.codefactor.io/repository/github/bbalouki/cmakeless/badge)](https://www.codefactor.io/repository/github/bbalouki/cmakeless)
[![codecov](https://codecov.io/github/bbalouki/cmakeless/graph/badge.svg?token=BZ4416XX4I)](https://codecov.io/github/bbalouki/cmakeless)
[![PyPI - Status](https://img.shields.io/pypi/status/cmakeless)](https://pypi.org/project/cmakeless/)
[![PyPI Downloads](https://static.pepy.tech/badge/cmakeless)](https://pepy.tech/projects/cmakeless)
[![PyPI version](https://img.shields.io/pypi/v/cmakeless.svg)](https://pypi.org/project/cmakeless/)
[![Python versions](https://img.shields.io/pypi/pyversions/cmakeless.svg)](https://pypi.org/project/cmakeless/)
[![CMake](https://img.shields.io/badge/CMake-3.25+-blue.svg)](https://cmake.org/)
[![C++20](https://img.shields.io/badge/C++-20-blue.svg)](https://isocpp.org/std/the-standard)
[![Typed](https://img.shields.io/badge/typing-strict-brightgreen.svg)](https://peps.python.org/pep-0561/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-brightgreen.svg)](LICENSE)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-grey?logo=Linkedin&logoColor=white)](https://www.linkedin.com/in/bertin-balouki-s-15b17a1a6)

**One command that turns on C++'s safety checks.** Add `quality=Quality()` to your project and run `cmakeless check`: it formats and analyzes your code, runs your tests under sanitizers, and tells you what it could not check.

```python
# cmakelessfile.py
from cmakeless import Project, Quality

project = Project("prices", version="1.0.0", cpp_std=20, quality=Quality())
prices = project.add_library("prices", sources=["src/*.cpp"], public_headers="include/")
tests = project.add_test("prices_tests", sources=["tests/*.cpp"])
tests.link(prices)
project.build()
```

```bash
$ cmakeless check
[cmakeless] check
  format     ok       every file is formatted
  tidy       ok       clean
  cppcheck   FAIL     1 finding(s)
  tests      FAIL     AddressSanitizer: heap-use-after-free ...
```

That one `quality=` argument is the whole setup for the checks. There is no `CMakeLists.txt`, `.clang-format`, `.clang-tidy`, `Doxyfile`, or shell script to write.

The same file also builds, tests, profiles, documents, and packages the project: [one toolchain for C++](#the-whole-toolchain-one-command-each), instead of a dozen to wire together.

> **It is still CMake underneath.** `CMakeless` generates a clean, standalone `CMakeLists.txt` and lets CMake and Ninja do the building, so every compiler, IDE, and package manager that works with CMake works with your project. Delete `CMakeless` tomorrow and the build keeps working.

---

## Table of contents

- [Why `CMakeless` exists](#why-cmakeless-exists)
- [The whole toolchain, one command each](#the-whole-toolchain-one-command-each)
- [Install](#install)
- [Safety as a switch](#safety-as-a-switch)
- [A concrete, end-to-end workflow](#a-concrete-end-to-end-workflow)
- [The design philosophy](#the-design-philosophy)
- [Feature tour](#feature-tour)
- [Built for every industry](#built-for-every-industry)
- [Where `CMakeless` fits](#where-cmakeless-fits)
- [What `CMakeless` will not do](#what-cmakeless-will-not-do)
- [FAQ](#faq)
- [Requirements](#requirements)
- [Learn more](#learn-more)

---

## Why `CMakeless` exists

Rust developers have `Cargo`. Python developers have `uv`, `ruff`, `mypy`, and `pyright`. C++ developers have tools just as good: `sanitizers`, `clang-tidy`, `cppcheck`, `libFuzzer`, `Doxygen`, and `CMake` itself. What they do not have is anything that puts them together.

So every C++ team assembles its own. Someone writes the CMake, someone copies a `.clang-tidy` from another repository, someone works out which sanitizer flags go on the link line and which do not exist on MSVC, and someone writes the script that runs it all in CI. Then that person leaves. Most projects never get that far, and ship without the checks that would have caught the bug.

C++ does not have to be rewritten in another language to be safe. It needs its own tools to be easy enough that everyone uses them.

**`CMakeless` makes them one tool.** You say what you want in `cmakelessfile.py`. `CMakeless` generates the build, configures each tool, runs it with the right flags for your compiler and platform, and reports the result in one place.

## The whole toolchain, one command each

| You want to                             | Run                                           | Instead of setting up                                |
| --------------------------------------- | --------------------------------------------- | ---------------------------------------------------- |
| Start a project                         | `cmakeless init`                              | A template repository, CI workflow, and tool configs |
| See what is missing on this machine     | `cmakeless doctor`                            | A wiki page of setup steps                           |
| Build                                   | `cmakeless build`                             | CMake, Ninja, ccache                                 |
| Run it                                  | `cmakeless run app`                           | Finding the binary                                   |
| Add a dependency                        | `app.depends("fmt/10.2.1")`                   | `FetchContent`, vcpkg, or Conan, plus a lockfile     |
| Test                                    | `cmakeless test`                              | GoogleTest, Catch2, or doctest, plus CTest           |
| Check everything                        | `cmakeless check`                             | A CI script nobody runs locally                      |
| Format                                  | `cmakeless format`                            | clang-format                                         |
| Find bugs without running               | `cmakeless lint`                              | clang-tidy and cppcheck                              |
| Find memory bugs and undefined behavior | `cmakeless test --sanitize=address,undefined` | Per-compiler sanitizer flags                         |
| Find data races                         | `cmakeless test --sanitize=thread`            | ThreadSanitizer                                      |
| Fuzz                                    | `cmakeless fuzz fuzz_parse`                   | libFuzzer, a corpus, an instrumented build           |
| Measure coverage                        | `cmakeless coverage`                          | gcov, llvm-cov, gcovr                                |
| Document                                | `cmakeless docs`                              | Doxygen and Graphviz                                 |
| Profile the program                     | `cmakeless perf app`                          | samply, perf, or callgrind                           |
| Profile the build                       | `cmakeless profile`                           | Ninja logs and Clang time traces                     |
| Optimize from real runs                 | `cmakeless pgo --train "..."`                 | A two-stage PGO build                                |
| Ship                                    | `cmakeless package`, `sbom`, `evidence`       | CPack, bills of materials, provenance                |
| Check before each commit                | `cmakeless hook`                              | A git hook                                           |
| Teach your coding assistant             | `cmakeless skill`                             | Explaining it every time                             |

## Install

```bash
$ pip install "cmakeless[tools]"
$ cmakeless doctor
```

The `tools` extra brings `clang-format`, `clang-tidy`, `codespell`, `gcovr`, and `Ninja`. Plain `pip install cmakeless` works too; you need Python 3.12+ and CMake 3.25+.

`cmakeless doctor` then lists every other tool `CMakeless` can drive, **what each one unlocks, and the command that installs it on your machine**:

```text
  code quality
    clang-tidy           ok      found at /usr/bin/clang-tidy
    cppcheck             missing not found on PATH
                                 unlocks: a second static analyzer in 'cmakeless lint' and 'cmakeless check'
                                 install: sudo apt install cppcheck
```

Nothing optional is ever required, and `CMakeless` never installs anything behind your back.

Then start a project, with its checks and CI already wired:

```bash
$ cmakeless init --template library
```

## Safety as a switch

`Quality()` turns on formatting, `clang-tidy`, `cppcheck`, and tests under `AddressSanitizer` and `UndefinedBehaviorSanitizer`. Every check is one argument:

```python
from cmakeless import Profile, Project, Quality, Rules

project = Project(
    "ledger",
    cpp_std=23,
    warnings="strict",
    profile=Profile.hardened(),  # OpenSSF hardening flags for release builds
    quality=Quality(
        tidy=Rules.core_guidelines() | Rules.cert(),
        threads=True,  # run the tests again under ThreadSanitizer
        fuzz_seconds=30,  # run every fuzz target
        min_coverage=80,
        docs=True,  # fail on broken documentation comments
    ),
)
```

`Quality.strict()` turns on all of them. Then:

```bash
$ cmakeless check            # at your desk
$ cmakeless check --fix      # apply the fixes the tools offer
$ cmakeless check --strict   # in CI: a check that proved nothing is a failure
```

A check that could not run, or had nothing to check, is reported as `skipped`, with the reason, and never as passed. Sanitizers only see code that runs, so a project with no tests gets `skipped`, not `ok`. The full guide is [The C++ toolchain](docs/toolchain.md).

---

## A concrete, end-to-end workflow

Here is what a real project looks like as it grows, from a single file to a shippable, tested, documented library. Every step is a few lines of `cmakelessfile.py`, and every verb is one `cmakeless` command.

### 1. Start with an executable and a library

```python
# cmakelessfile.py
from cmakeless import Project

project = Project("mygame", version="1.0.0", cpp_std=23, warnings="strict")

engine = project.add_library(
    "engine",
    sources=["src/engine/*.cpp"],  # globs expand in Python and are validated
    public_headers="include/",
    kind="static",  # "static" | "shared" | "header_only"
)

app = project.add_executable("mygame", sources=["src/main.cpp"])
app.link(engine)  # visibility inferred; no PUBLIC/PRIVATE guessing

project.build()
```

```bash
$ cmakeless build
```

### 2. Add a dependency in one line

```python
app.depends("fmt/10.2.1")  # find_package first, else FetchContent, pinned in cmakeless.lock
```

`CMakeless` remembers that the target is `fmt::fmt`, not `fmt`, writes a lockfile so CI and teammates get byte-identical trees, and can generate a `vcpkg.json` or `conanfile.txt` if you opt into a package manager.

### 3. Test as a first-class verb (GoogleTest by default)

```python
tests = project.add_test("engine_tests", sources=["tests/*.cpp"])  # framework="gtest" by default
tests.link(engine)
```

```bash
$ cmakeless test                       # fetches GoogleTest, registers every case with CTest, runs them
$ cmakeless test --sanitize=address    # the same suite in a sanitized build tree
```

Prefer Catch2 or doctest? Pass `framework="catch2"` or `framework="doctest"`.

### 4. Ship Python bindings (pybind11 by default)

```python
bindings = project.add_python_module(
    "mygame_core", sources=["src/bindings.cpp"]
)  # binding="pybind11"
bindings.link(engine)
```

```bash
$ cmakeless build
$ python -c "import mygame_core; print(mygame_core.__doc__)"
```

`CMakeless` locates the invoking interpreter's development headers, fetches pybind11 (or nanobind, with `binding="nanobind"`, which also gets `.pyi` stubs), builds the extension, and copies it into your current environment, so `import` just works.

The generated `find_package(Python ...)` floor defaults to `CMakeless`'s own supported Python version, not whichever interpreter happens to run `cmakeless`, so the same `cmakelessfile.py` always emits the same `CMakeLists.txt`, on any machine. Pass `python_version="3.13"` to `add_python_module(...)` to raise it.

### 5. Configurations, install, and package

```python
from cmakeless import Preset

project.add_preset(Preset("debug", optimize="none", sanitize=["address"]))
project.add_preset(Preset("release", optimize="release", lto=True))
project.add_preset(Preset("ci", inherits="release", options={"MYGAME_BUILD_TOOLS": False}))

project.install(
    engine, headers=True
)  # export set + Config.cmake, so others can find_package(mygame)
project.install(app)
project.package(formats=["zip", "deb"])  # CPack
```

```bash
$ cmakeless build --preset release      # from a generated CMakePresets.json, its own build tree
$ cmakeless install --prefix dist       # GNUInstallDirs-correct layout
$ cmakeless package                      # CPack archives
```

Prefer a project-wide default without presets? Set them right on the project:

```python
project.optimize = "release"
project.lto = True
```

### 6. Commit the output, walk away any time

`compile_commands.json` always lands at the project root (clangd, clang-tidy, and every editor just work), and `ccache`/`sccache` is wired in automatically when found. The generated `CMakeLists.txt` is honest, standalone CMake: commit it, open it in CLion or Visual Studio, or delete `CMakeless` entirely. Your build keeps working either way, because `cmakeless build` and `python cmakelessfile.py` both do nothing more than emit that file and hand it to CMake; the file was always the real artifact.

### 7. Test the build description itself

Build scripts are code, so test them. `load_project()` loads the description without configuring or compiling anything, and the `cmake_snapshot` fixture, registered with pytest when `CMakeless` is installed, records the generated CMake so every change to it shows up in review:

```python
from cmakeless import load_project


def test_every_target_is_hardened() -> None:
    project = load_project("cmakelessfile.py")
    assert project.target("app").links_to("engine")
    for name in project.target_names:
        assert "/guard:cf" in project.target(name).cmake()


def test_the_generated_cmake_matches_the_snapshot(cmake_snapshot) -> None:
    cmake_snapshot()  # record with: pytest --update-cmake-snapshots
```

These tests run in milliseconds on any machine with Python. See [Testing build descriptions](docs/testing.md).

---

## The design philosophy

> **Your job is the code. The tools are ours.**

The ecosystem already has the right engines. What it lacks is a driver. So `CMakeless` replaces none of them: CMake configures, Ninja builds, `clang-tidy` analyzes, the compiler sanitizes. `CMakeless` knows how to set each one up, which flags each compiler needs, and what to do with the answer.

The name follows the same idea as _serverless_: the servers did not vanish, you stopped having to think about them. CMake did not vanish either, and neither did the other tools.

Six commitments follow, and this project is judged against them:

1. **One file, one command.** Everything about the project is in `cmakelessfile.py`. If using a tool means writing its config file first, we have not finished.
2. **Opt in with a switch.** Each check is one argument with a sensible default. Nothing you did not ask for changes your build.
3. **Say what was not checked.** A missing tool, an unsupported sanitizer, or a project with no tests is reported. A green result means the check ran and had something to check.
4. **Fail early, in Python.** A missing source file, a misspelled option, or a dependency cycle is caught before CMake runs, with a stack trace that points at your own file.
5. **Delegate, never reimplement.** We drive the best existing tool for each job, and honor its own config file when you have one.
6. **No lock-in.** The generated `CMakeLists.txt` is modern, readable, and standalone. Leaving must always be a boring afternoon.

### Why Python

C++ teams already have it: it runs the test scripts, code generators, and CI glue. A real language gives you loops, functions, autocomplete, type checking, a debugger, and [unit tests for the build itself](docs/testing.md), none of which the CMake language has. The longer answer, including why not C++, is in the [FAQ](docs/faq.md).

---

## Feature tour

| You write (Python)                                                              | We handle (the CMake ritual you skip)                                                                         |
| ------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| `project.add_library(..., kind="shared")`                                       | `add_library`, PIC, `__declspec(dllexport)` export headers, visibility                                        |
| `app.link(engine)` / `lib.link(dep, public=True)`                               | the correct `PUBLIC`/`PRIVATE`/`INTERFACE` keyword, every time                                                |
| `app.depends("fmt/10.2.1")`                                                     | `find_package`-then-`FetchContent` fallback, pinned hashes, `cmakeless.lock`, vcpkg/Conan manifests           |
| `project.warnings = "strict"`                                                   | `/W4 /permissive-` on MSVC, `-Wall -Wextra -Wconversion ...` on GCC/Clang                                     |
| `target.sanitize = ["address"]`                                                 | sanitizer flags on **both** compile and link, per-compiler, rejected loudly where unsupported                 |
| `project.add_test(...)`                                                         | GoogleTest/Catch2/doctest fetch, `enable_testing()`, per-case CTest discovery, Windows DLL paths              |
| `project.add_python_module(...)`                                                | pybind11/nanobind fetch, `find_package(Python)`, `<backend>_add_module`, stubs, env install                   |
| `project.add_preset(Preset(..., options=, env=, inherits=))`                    | `CMakePresets.json`, per-preset out-of-source build trees, multi-config support                               |
| `app.link_options(...)` / `When.compiler(...)`                                  | `target_link_options`, generator-expression guards, no manual `$<...>` syntax                                 |
| `project.option(...)` / `cmakeless options`                                     | `option()`/`set(... CACHE ...)`, discoverable without reading the script                                      |
| `project.add_command(...)` / `add_custom_target(...)`                           | `add_custom_command(OUTPUT ...)`/`add_custom_target` wiring, argv-safe (`VERBATIM`)                           |
| `project.install(...)` / `project.package(...)`                                 | `install(TARGETS ...)`, export sets, `Config.cmake`, version files, CPack                                     |
| `project.include(...)` / `project.include_module(...)`                          | reflecting a `.cmake` file or module through real CMake, never a hand-written parser                          |
| `project.cmake_globals()`                                                       | any CMake variable (`WIN32`, `ANDROID`, `CMAKE_CXX_COMPILER_ID`, ...) as `hasattr(cmake, ...)`                |
| `Toolchain.arm_none_eabi()` / `.ios()` / `.android(ndk=...)` / `.emscripten()`  | a curated cross-compilation toolchain gallery, each validated with a helpful error                            |
| `Project(quality=Quality())` / `cmakeless check`                                | clang-format, clang-tidy, cppcheck, sanitized tests, fuzzing, coverage, and docs, configured and run together |
| `cmakeless format` / `docs` / `perf`                                            | clang-format, Doxygen, and samply or perf, with no config files                                               |
| `project.lint(clang_tidy=True)` / `target.lint(...)`                            | `CXX_CLANG_TIDY`/`CXX_INCLUDE_WHAT_YOU_USE`, project-wide with a per-target override                          |
| `cmakeless sbom` / `cmakeless vendor` / `--offline`                             | a CycloneDX/SPDX bill of materials, dependency vendoring, and zero-network builds                             |
| `cmakeless doctor`                                                              | every tool `CMakeless` can drive, what each unlocks, and how to install it here                               |
| `project.add_library(..., modules=["src/*.cppm"])`                              | `target_sources(... FILE_SET CXX_MODULES ...)`, import-graph scanning, a per-project CMake 3.28 floor         |
| `sources=["main.cpp", "hal.c", "startup.S", "k.cu"]`                            | `LANGUAGES CXX C ASM CUDA` inferred from suffixes; `c_std=` only where C compiles                             |
| `app.link(System.threads())` / `System.library(...)` / `Imported(...)`          | `find_package(Threads)`, OS libraries, Apple frameworks, imported targets, `when=` guards                     |
| `Project(profile=Profile.hardened() \| Profile.reproducible())`                 | OpenSSF hardening flags, reproducible paths, per syntax and linker family, clang-cl included                  |
| `target.cpu = Cpu.x86_64(level="v3")`                                           | `-march=x86-64-v3` / `/arch:AVX2`, never an accidental `-march=native`                                        |
| `project.install(app, component=, rpath="relative", runtime_dependencies=True)` | components, `$ORIGIN` RPATH, bundled DLLs/.so files, CPS and pkg-config exports, CPack metadata               |
| `Project(supply_chain="strict")` / `cmakeless audit`                            | no trust-on-first-use pins, no plain HTTP, recorded pin provenance, reproducible SBOMs                        |
| `cmakeless coverage` / `fuzz` / `pgo` / `profile` / `lint --report sarif`       | instrumented build trees, libFuzzer, two-stage PGO, Perfetto traces, code-scanning SARIF                      |
| `cmakeless evidence` / `cmakeless verify`                                       | manifest, toolchain, SBOM, SLSA provenance, hashes, JUnit; a bit-for-bit rebuild check                        |
| `cmakeless import --check` / `init --template embedded`                         | an existing CMakeLists.txt converted from the File API codemodel; six project templates                       |
| `Workspace()` / `Cache.sccache(backend="s3")` / `target.extend(...)`            | monorepos with one lockfile, shared compiler caches, plugin extensions                                        |
| `load_project("cmakelessfile.py")` / the `cmake_snapshot` fixture               | unit tests and reviewed CMake snapshots for the build itself, no compiler or CMake needed                     |
| `project_from_conanfile(self)` inside a Conan recipe's `generate()`             | `conanfile.py` as the only project file: versions and CMake names from the Conan graph, no lockfile           |
| `target.raw_cmake("...")` / `project.raw_cmake_file("...")`                     | the escape hatch: verbatim CMake, fenced with its `cmakelessfile.py` origin                                   |

Watch progress through the Observer API, read the configured build as Python objects via the CMake File API, and query any CMake variable before you have emitted a single line:

```python
from cmakeless import Observer, Project, StepFinished


class Timer:
    def on_event(self, event):
        if isinstance(event, StepFinished):
            print(f"{event.step} finished ({event.exit_code})")


project = Project("app", cpp_std=20)
project.add_executable("app", sources=["src/main.cpp"])
project.add_observer(Timer())

for target in project.targets_info():  # read from CMake's File API, not scraped text
    print(target.name, target.type, target.artifacts)

info = project.cmake_info()  # the resolved generator, compiler, and system
print(info.generator, info.system_name, [c.compiler_id for c in info.compilers])

cmake = project.cmake_globals()  # any CMake variable, at description time
if hasattr(cmake, "ANDROID"):  # mirrors CMake's if(DEFINED ANDROID)
    app.link(android_only_dependency)
```

The full before/after catalog lives in [FEATURES](docs/FEATURES.md), and what the 1.0 version number promises is in [STABILITY](docs/stability.md).

## Built for every industry

| You build                          | What `CMakeless` gives you                                                                                                                                                                                                                       |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Games**                          | clang-cl and MSVC treated correctly, unity builds and PCH, shader and asset pipelines (`add_shaders`, `add_assets`), plugin DLLs (`kind="plugin"`), Windows GUI and macOS bundles (`gui=True`), Qt (`use_qt`), runtime DLLs bundled into the ZIP |
| **Finance**                        | `Profile.low_latency()` and `hardened()`, pinned CPU levels, two-stage PGO, `supply_chain="strict"`, pin audits, SLSA provenance, signed installers                                                                                              |
| **Engineering and HPC**            | C, CUDA, HIP, ISPC, and Fortran sources in one project, `cuda_architectures`, Intel oneAPI and NVHPC in `When.compiler()`, coverage and profiling verbs                                                                                          |
| **Aerospace, automotive, medical** | `Profile.safety_critical()` and `reproducible()`, `cmakeless verify`, `cmakeless evidence` bundles, MISRA-, AUTOSAR-, and CERT-oriented clang-tidy rule sets, SARIF reports, linker scripts and map files, bare-metal and QNX toolchains         |
| **Embedded**                       | ASM startup files, `object` libraries, `Profile.embedded()`, `post_build("objcopy", ...)`, `Cpu.arm(core=...)`, the `embedded` template                                                                                                          |

None of this needed a new engine: every feature is ordinary CMake, written for you.

## Where `CMakeless` fits

| Tool                            | Builds                          | Dependencies     | Format, lint, sanitize, fuzz, docs | You keep the CMake ecosystem? |
| ------------------------------- | ------------------------------- | ---------------- | ---------------------------------- | ----------------------------- |
| **`CMakeless`**                 | Through CMake                   | Yes, any backend | **Built in, one switch each**      | **Yes, entirely**             |
| Raw CMake                       | Yes                             | By hand          | You wire each one                  | Yes                           |
| Meson, xmake, premake, Bazel    | With their own engine or format | Varies           | Partly, varies by tool             | No                            |
| vcpkg, Conan                    | No                              | Yes              | No                                 | Yes                           |
| scikit-build-core, meson-python | Python packages                 | No               | No                                 | Reverse problem               |

If a tool understands CMake, it understands your `CMakeless` project, because the output _is_ CMake.

## What `CMakeless` will not do

Boundaries, stated as promises, not limitations we hope to lift later:

- **It will not reimplement the tools it drives.** Compilation scheduling and incremental rebuilds belong to CMake and Ninja, formatting to clang-format, analysis to clang-tidy and cppcheck. We make them work together.
- **It will not install software without being asked.** `cmakeless doctor` tells you the command; you run it.
- **It will not promise bug-free code.** The tools catch most of the bugs they are designed for, in the code your tests reach. They are not a proof.
- **It will not invent a DSL.** `cmakelessfile.py` is plain Python, forever. Any proposal that adds `CMakeless`-only semantics to Python syntax is rejected on arrival.
- **It will not hold your project hostage.** The generated CMake is readable, committable, and standalone. Leaving must always be boring.

## FAQ

**Do I have to use all of it?**
No. `cmakeless build` works alone, and each check is opt in. Start with `Quality()` and turn off what you do not want: `Quality(cppcheck=False)`.

**I already have a `.clang-format` and `.clang-tidy`. Will they be used?**
Yes, as they are. The built-in defaults apply only when a project has none.

**Is this production-ready?**
Yes. `CMakeless` 1.x keeps a frozen public API behind a Semantic Versioning promise (every 1.x release only adds to it), enforced by a golden-file test that fails CI on any unannounced signature change. Breaking changes mean 2.0, and anything removed gets a deprecation warning naming its replacement for at least one minor version first. The full contract is in the [stability policy](docs/stability.md).

**Why not just use Meson, Bazel, or xmake?**
Because you would be leaving the CMake ecosystem behind: vcpkg, Conan, every IDE, every CI action, every existing library's build. `CMakeless` keeps all of that and only replaces the part everyone actually hates: writing the CMake language by hand.

**Isn't Python, then CMake, then Ninja overkill?**
Python runs only when the description changes, and loading plus generating takes about 10-15 ms. The generated `CMakeLists.txt` builds without Python, so IDEs, Conan, vcpkg, and anyone who clones the repository see a plain CMake project; commit it and gate drift with `cmakeless diff --exit-code`. The longer answer is in the [FAQ](docs/faq.md#isnt-python-then-cmake-then-ninja-overkill).

**Why not write the build configuration in C++?**
A C++ description must be compiled before it can choose the compiler, which is its own job, and every edit would add a compile step. The generated CMake would be the same, and the testability people want from it already exists in Python. The full reasoning is in the [FAQ](docs/faq.md#why-not-write-the-build-configuration-in-c).

**Can I use `CMakeless` from my `conanfile.py`?**
Yes. Call `project_from_conanfile(self)` in the recipe's `generate()` method: Conan keeps the packages and the build, `CMakeless` writes the `CMakeLists.txt`, and versions are written once, in `requires`. `CMakeless` itself never depends on Conan. See [Conan recipes](docs/conan.md).

**Does this only work with Ninja and Clang, or does it support MSVC/Visual Studio too?**
CMake's generator selection is untouched. `CMakeless` drives whichever generator CMake supports on your platform (Ninja, Visual Studio, Makefiles). MSVC works like any other CMake-driven MSVC project.

**Can I still hand-edit the generated `CMakeLists.txt`?**
You can, but the point is you should not have to. It regenerates from your `cmakelessfile.py` on every build, so hand edits get silently overwritten. Use `target.raw_cmake(...)` or `project.raw_cmake_file(...)` for anything the API does not model yet.

**How is this different from scikit-build-core or meson-python?**
Those solve the reverse problem: using CMake or Meson to build a _Python package_ that happens to contain C++. `CMakeless` is for C++ projects, full stop; Python is the authoring language, not the packaging target.

**Do I need CMake installed?**
To build, yes: CMake 3.25+ on `PATH`, same as any CMake project. Generating `CMakeLists.txt` from a `cmakelessfile.py` works without CMake present at all, with one exception: `project.include(...)`/`project.include_module(...)`/`project.cmake_globals(...)` reflect real CMake behavior by running it the moment they are called, since there is no other honest way to know what a `.cmake` file defines, or what a given platform sets, without asking CMake directly. A script that never calls any of them still generates without CMake.

**What happens if I stop using `CMakeless` later?**
Delete it. The generated `CMakeLists.txt` is standalone, readable, modern CMake with no `CMakeless` runtime dependency. Commit it and walk away.

## Requirements

- Python 3.12+
- CMake 3.25+ on `PATH` (only for building; generation works without it).
  Projects that declare C++20 module interfaces need CMake 3.28+, and only
  then: `CMakeless` raises the generated floor per project, never globally.
- One runtime dependency, [Typer](https://typer.tiangolo.com/), for the CLI.
- Everything else is optional: `cmakeless doctor` says what each tool unlocks.
  CPS exports need CMake 4.3+.

## Learn more

- [The C++ toolchain](docs/toolchain.md): Every check, verb, and tool, and which platforms support what.
- [INTRODUCTION](docs/INTRODUCTION.md): The full story of why `CMakeless` exists.
- [FEATURES](docs/FEATURES.md): Everything it does for you, with before/after comparisons against raw CMake.
- [ARCHITECTURE](docs/ARCHITECTURE.md): How it is designed, layer by layer.
- [ROADMAP](docs/ROADMAP.md): Where it is going.
- [Tutorial](docs/tutorial.md): A ten-minute, linear walkthrough for a first project.
- [Cookbook](docs/cookbook.md): Task-oriented recipes for common jobs.
- [Testing build descriptions](docs/testing.md): Unit tests and CMake snapshots for `cmakelessfile.py`.
- [Conan recipes](docs/conan.md): `conanfile.py` as the only project file, with `CMakeless` writing the CMake.
- [FAQ](docs/faq.md): Design questions, including why the build is described in Python rather than C++.
- [Migration guide](docs/migration.md): Bringing `CMakeless` into a project that already has a hand-written `CMakeLists.txt`.
- [Stability promise](docs/stability.md): What the 1.0 version number covers, how deprecations work, and how the promise is enforced in CI.
- [Benchmarks](docs/benchmarks.md): Measured free-threaded parallelism wins, with the method.
- [CONTRIBUTING](CONTRIBUTING.md): Why your scars from CMake make you exactly the contributor we need.
- [Examples](examples/): Smallest first, up to a full real-world capstone.

Write the C++. Let the tools take care of themselves.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

The CMake files `CMakeless` generates are your project's output, not derivative
works of `CMakeless`: they carry no license obligation back to this project.
