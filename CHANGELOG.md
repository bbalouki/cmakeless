# Changelog

All notable changes to CMakeless are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.3.1]

A green result now means a check had something to check. Thanks to the reviewer
who found that `cmakeless check` said `ok` for a project with no tests.

### Fixed

- **`cmakeless check` no longer reports `ok` when nothing was checked.** These are
  now `skipped`, with the reason, and fail `--strict`:
  - `tests`, `threads`, `memcheck`, and `coverage` when no test is declared;
  - `tests`, `threads`, and `memcheck` when every test is empty, disabled, or
    skipped;
  - `fuzz` when no fuzz target is declared;
  - `format`, `spelling`, `tidy`, and `cppcheck` when there is no file to read.
- `tidy` and `cppcheck` failed on a header-only library, and suggested installing
  Ninja. They are now `skipped`.
- Disabled tests were reported to observers and `--json` as passed.

### Changed

- Every `cmakeless init` template now has a C++ test of its own code. A project
  scaffolded by 1.3.0 from the `app`, `game`, `embedded`, `python-ext`, or
  `low-latency` template has none, so its CI, which runs `check --strict`, fails
  until you add one with `project.add_test()`.

## [1.3.0]

One toolchain for C++ (ROADMAP.md Phase 14): CMakeless now sets up and runs the
tools that make C++ safe, not only the build. Every API change is additive.

### Added

- **`Quality` and `cmakeless check`.** One argument, `Project(quality=Quality())`,
  opts into clang-format, clang-tidy, cppcheck, codespell, tests under
  sanitizers, ThreadSanitizer, Valgrind, fuzzing, minimum coverage, and Doxygen
  warnings, each with its own switch. `Quality.strict()` turns on all of them.
  `check` takes `--fix`, `--fast`, `--strict`, and `--output`, and reports a
  check that could not run as skipped, never as passed.
- **`cmakeless format`** and `format --check`, with a built-in style when the
  project has no `.clang-format`.
- **`cmakeless docs`** and `project.docs()`: Doxygen without a Doxyfile.
- **`cmakeless perf`**: profile an optimized run with samply, perf, or callgrind.
- **`cmakeless hook`**: a git pre-commit hook that runs `check --fast`.
- **`cmakeless skill`**: installs a skill that teaches coding assistants to use
  CMakeless, with links to the documentation, examples, and source.
- **`cmakeless doctor` covers the whole toolchain**: every tool, what it unlocks,
  and how to install it on this machine, plus `--json`.
- **`pip install "cmakeless[tools]"`** brings clang-format, clang-tidy, codespell,
  gcovr, and Ninja, and CMakeless finds them even when installed with pipx or uv.
- `cmakeless lint` runs in parallel and gains `--fix`, `--jobs`, and cppcheck
  findings when `quality=` is set. SARIF reports hold one run per tool.
- `Rules.recommended()`, `Project.version`, example 21, and the guide
  [The C++ toolchain](docs/toolchain.md).

### Changed

- **Undefined behavior fails the test.** UndefinedBehaviorSanitizer only prints by
  default, so `cmakeless test --sanitize=undefined` could pass with errors in its
  log. Set `UBSAN_OPTIONS` to choose otherwise.
- **`cmakeless fuzz` instruments every target**, in its own tree at `build/fuzz`.
  Only the fuzz target was instrumented before, so the fuzzer could not see into
  the libraries it was testing.
- Sanitized targets compile with the Microsoft STL's container annotations off on
  Windows, and ASan presets built with Clang there use the release C runtime.
- `cmakeless lint` uses `Rules.recommended()` when the project has neither
  `project.lint()` nor a `.clang-tidy`, and reports only the project's own files.
- New projects are scaffolded with `quality=Quality()` and a strict CI check.

### Fixed

- `cmakeless lint` reported no findings when the generator wrote no compile
  database, although nothing had been read. It is now an error.
- Sanitized tests on Windows failed to link against GoogleTest and, with Clang,
  failed to start because the runtime was not on `PATH`.
- `binding="nanobind"`, and the `python-ext` template that uses it, failed to
  configure: the downloaded archive lacked a submodule. It now comes from PyPI.
- `cmakeless coverage` and `cmakeless pgo` with Clang failed on Debian and Ubuntu,
  whose LLVM helpers are not on `PATH`. The ones beside the compiler are used now.
- `cmakeless pgo --train` could not start a relative path or a name without `.exe`
  on Windows, and a missing program ended in a traceback.
- `cmakeless run` output appeared before CMakeless's own when redirected.

## [1.2.0]

Build descriptions you can test, and Conan recipes as the only project file
(ROADMAP.md Phase 13). Every change is additive: the public API golden
snapshot only gained names, and the generated CMake for an unchanged
description is identical.

### Added

- **Tests for the build itself.** `load_project()` runs a `cmakelessfile.py`
  without configuring, compiling, downloading, or writing anything, and
  returns a `ProjectView` with `target_names`, `dependencies`,
  `subproject()`, `cmake()` (every generated file, in memory), and
  `target()`. A `TargetView` exposes `kind`, `sources`, `links`, `defines`,
  `links_to()`, and the exact CMake the target contributes.
- **CMake snapshots.** `assert_cmake_snapshot()` and the `cmake_snapshot`
  pytest fixture, registered automatically through a `pytest11` entry point,
  compare the generated CMake with a reviewed copy and fail with a unified
  diff. `pytest --update-cmake-snapshots` records it. Snapshot headers show
  `<version>`, so upgrading cmakeless alone never breaks them, and recorded
  files carry a `.snapshot` suffix so `.gitignore` rules for generated
  `CMakeLists.txt` files never drop them.
- **Templates ship a build test.** Every `cmakeless init` template writes
  `tests/test_build_description.py`, and its CI workflow runs it.
- **Conan recipes.** `project_from_conanfile(self)`, called from a recipe's
  `generate()`, takes the root, name, version, and C++ standard from the
  recipe and declares every host package under the names CMakeDeps
  generates. Conan keeps the packages and the build; cmakeless never imports
  Conan.
- **Provided packages.** `project.dependencies.provide(name, version, ...)`
  declares a package another tool already installed, so `depends("fmt")`
  works by bare name; a contradicting version is an error. The new
  `"provided"` package manager emits plain `find_package()` calls (without a
  version CMake cannot compare) and writes no `cmakeless.lock`.
- Examples 19 (`conanfile.py` as the only project file) and 20 (policy and
  snapshot tests for a description), plus guides for testing descriptions,
  Conan recipes, and an FAQ explaining why descriptions are Python, not C++.

## [1.1.0]

The industry release (ROADMAP.md Phases 6 to 12). Every change is additive:
a 1.0 build description keeps working unchanged, and the public API golden
snapshot only gained names and keyword arguments with defaults. The
generated CMake for an unchanged description changes in three deliberate
ways, each listed under "Changed".

### Added

- **Every language, not just C++.** Source languages are inferred from
  suffixes (`.c`, `.S`/`.s`, `.asm`, `.cu`, `.hip`, `.ispc`, Fortran, `.m`,
  `.mm`), so `project()` enables `C`, `ASM`, `CUDA`, and the rest on its own.
  `Project(c_std=11)` and `target.c_std` declare the C standard on targets
  that compile C. An unknown suffix prints a notice instead of being silently
  listed.
- **Typed links**: `System.threads()`, `System.library("ws2_32")`,
  `System.framework("Metal")` (a no-op off Apple platforms), and
  `Imported("Vulkan::Vulkan")`, accepted by every `link()`. `link()` and
  `depends()` take `when=`.
- **Target vocabulary**: `kind="object"` and `kind="plugin"` libraries;
  `version=`/`soversion=`; `output_name`, `visibility`, `gui`,
  `msvc_runtime`, `linker_script`, `map_file`, `post_build(...)`,
  `cuda_architectures`, per-target `warnings` and `warnings_as_errors`,
  `target.file`, and `use_qt(6, components=[...], resources=[...])`.
- **Profiles**: `Profile.hardened()`, `.reproducible()`, `.low_latency()`,
  `.embedded()`, and `.safety_critical()`, composable with `|`, on the
  project or per target.
- **Typed CPU targeting**: `Cpu.x86_64(level="v3")`,
  `Cpu.arm(core=..., fpu=..., float_abi=...)`, and `Cpu.native()`.
- **Warnings**: a `"max"` preset (the cpp-best-practices set) and
  `project.warnings_as_errors` through `COMPILE_WARNING_AS_ERROR`.
- **Tests**: `timeout`, `labels`, `env`, `working_directory`, `serial`,
  `will_fail`, and fixture attributes, forwarded to discovered cases.
  `cmakeless test` gained `--filter/-R`, `--label/-L`, `--repeat`, `--junit`,
  `--jobs`, and `--config`.
- **Shipping**: `install()` takes `component=`, `rpath="relative"`,
  `destination=`, and `runtime_dependencies=True`, and accepts Python
  modules. Also new: `install_files(...)`, `export(cps=..., pkg_config=...)`
  (CPS raises only that project's floor to CMake 4.3), CPack metadata on
  `package(...)`, six more CPack formats, and `sign(windows=..., macos=...)`
  with `Signing.signtool(...)`/`Signing.codesign(...)`.
- **Installing C++20 module interfaces** (`FILE_SET CXX_MODULES` plus
  `CXX_MODULES_DIRECTORY`), which CMake 4.4's documentation shows is no
  longer experimental.
- **Supply chain**: `Project(supply_chain="strict")` refuses
  trust-on-first-use pins, plain HTTP, and system packages not named in
  `project.allow_system(...)`. `cmakeless.lock` records each pin's
  provenance (`pin_source`); `cmakeless audit` reports it, and
  `--approve` records a review. `cmakeless lock --package NAME` refreshes
  one pin, and `cmakeless search` queries the registry.
- **Workflow verbs**: `run`, `explain`, `diff`, `audit`, `matrix`,
  `coverage`, `fuzz` (with `project.add_fuzz_target(...)`), `pgo`, `profile`
  (Ninja log plus Clang time traces, written as a Perfetto trace), `lint`
  (`--report sarif`), `evidence` (manifest, toolchain, SBOM, SLSA
  provenance, output hashes, JUnit), `verify` (two builds, bit-identical
  check), `import` (an existing CMake project to `cmakelessfile.py`, read
  from the File API codemodel; `--check` proves the conversion), and `init
  --template` with six templates plus a `cmakeless.templates` plugin group.
- **Build flags** on `build`/`configure`: `--target`, `--jobs/-j`,
  `--config`, `--verbose/-v`, `--fresh`, `--define/-D`, and `--json` (every
  progress event as a JSON line).
- **Workspaces**: `cmakelessworkspace.py` with `Workspace(lockfile=...)` and
  `ws.add(...)`, one shared lockfile, `--project`, and `--affected-since`.
- **Compiler caches**: `Cache.ccache(remote=..., max_size=...)` and
  `Cache.sccache(backend=..., bucket_env=...)` assigned to `project.cache`.
- **Compliance lint**: `Rules.misra_cpp_2023()`, `.autosar()`, `.cert()`,
  `.core_guidelines()`, and `.modern()` for `lint(clang_tidy=...)`, plus
  `lint(cppcheck=True)`.
- **Assets**: `project.add_shaders(...)` (dxc, glslc, glslangValidator,
  slangc) and `project.add_assets(...)`.
- **Plugins**: `cmakeless.register_extension(...)`, `target.extend(name,
  ...)`, and the `cmakeless.extensions` entry-point group, with output fenced
  by extension name and version.
- **Observer events**: `DependencyResolved` and `TestFinished`, plus
  `JsonObserver`.
- **Diagnostics** name the target and `cmakelessfile.py` line that owns a
  failing source, and emit GitHub Actions annotations in CI.
- **Platforms and compilers**: `When.platform()` accepts `ios`, `android`,
  `emscripten`, `freebsd`, `qnx`, `vxworks`, and `bare_metal`;
  `When.compiler()` accepts `intel` and `nvhpc`. `add_subproject(when=...)`
  renders an `if()` block.
- Examples 14 to 18: mixed languages, profiles, shipping, a workspace, and
  quality verbs.

### Changed

- **clang-cl gets MSVC-syntax flags.** Warning and sanitizer flags now key
  on the compiler frontend through a `CMAKELESS_MSVC_SYNTAX` variable,
  instead of `CXX_COMPILER_ID`. Before, clang-cl received `-Wall`, which it
  reads as `-Weverything`. Projects with a warning preset or sanitizers now
  emit a short syntax preamble.
- **Fetched dependencies are `SYSTEM`**, so their headers never trip this
  project's warning flags. They are also wrapped in
  `CMAKE_POLICY_VERSION_MINIMUM 3.5`, so packages with an ancient floor
  configure under CMake 4. CMake 3 ignores that variable.
- **Bills of materials are reproducible**: identifiers derive from the
  lockfile, and the timestamp honors `SOURCE_DATE_EPOCH`, then the git HEAD
  commit time.
- Archive downloads stream in 1 MiB chunks and retry transient failures,
  and URL schemes are checked before any fetch. Plain HTTP warns by default
  and fails in strict mode.
- The driver picks its default generator when it runs rather than when it
  is constructed, so the result follows the PATH at build time.
- CI pins every action to a commit SHA, defaults to `contents: read`, and
  tests Python 3.14 and 3.14t, CMake 3.25, 3.28, and latest, and Clang,
  clang-cl, and GCC. A new security workflow runs pip-audit and bandit.

### Fixed

- Rebuilding subprojects during dependency resolution no longer drops
  per-subproject settings.
- Python modules are configured against the interpreter running cmakeless
  (`-DPython_EXECUTABLE`), so a free-threaded 3.14t build no longer produces
  a GIL-ABI extension that segfaults on import.

## [1.0.1]

A supply-chain fix for the `docs` extra. No change to the package itself:
`cmakeless` still has exactly one runtime dependency, and nothing about the
build description API, the CLI, or the generated CMake moved.

### Fixed

- **The `docs` extra's five pinned packages are back on their audited
  versions.** `griffe`, `mkdocstrings-python`, `mkdocs-gen-files`,
  `mkdocs-literate-nav` and `mkdocs-section-index` had been bumped by
  automation to releases that hand their import namespace to `griffelib`,
  `griffecli`, or `properdocs`, which is exactly what the comments beside
  those pins warn against. They are pinned back to `griffe==1.15.0`,
  `mkdocstrings-python==2.0.2`, `mkdocs-gen-files==0.6.0`,
  `mkdocs-literate-nav==0.6.2` and `mkdocs-section-index==0.3.10`, all of
  which build the documentation unchanged.

  Only `pip install cmakeless[docs]` and the project's own documentation
  build were ever affected; `pip install cmakeless` installs Typer and
  nothing else, so no runtime install pulled these packages.

### Changed

- `.github/dependabot.yml` now ignores those five packages, so the pins move
  only when a human re-audits the newer release. They are pinned for
  supply-chain reasons rather than compatibility, which is not a distinction
  an automated version bump can make.

## [1.0.0]

The stability promise (see ROADMAP.md Phase 5.6). CMakeless moves from beta to
Production/Stable: the public API is frozen behind Semantic Versioning and a
golden-file test that fails CI on any unannounced change, C++20 module
interfaces are modelled, the license is now Apache-2.0, and the CLI is built on
Typer.

### Added

- **C++20 module interfaces.** `project.add_library(..., modules=[...])`,
  `project.add_executable(..., modules=[...])`, and
  `target.add_module_sources(...)` declare module interface units, emitted as
  `target_sources(<target> <visibility> FILE_SET CXX_MODULES FILES ...)`.
  Visibility is `PUBLIC` for a library, so consumers can `import` it, and
  `PRIVATE` for anything nothing links against. Globs expand and are validated
  in Python exactly like `sources=`, and a module-only target needs no
  `sources=` at all.
- The emitted `cmake_minimum_required` floor is now computed per project:
  `3.28` when the tree declares module interfaces, the previous `3.25`
  otherwise. Projects that declare none emit byte-identical output to 0.5.5.
- Freeze-time validation for module interfaces: the target must compile as
  C++20 or later, a file may not be declared as both a source and a module
  interface, a header-only library may not declare one, and installing or
  exporting a target that declares one is refused while CMake's own support
  for shipping built module interfaces remains experimental.
- `cmakeless doctor` gained a `modules` check reporting whether the local
  CMake reaches 3.28 and whether the selected generator scans for module
  dependencies. `cmakeless.driver.generators` gained `CXX_MODULES_FAMILIES`
  and `supports_cxx_modules(...)`.
- `examples/13_cxx_modules`: a module-only library imported by an executable,
  with no header and no include directory anywhere.
- `docs/stability.md`, a new page stating what the version number covers, what
  it does not, how deprecations work, and how all of it is enforced in CI.
- `cmakeless.deprecated(...)` and `cmakeless.warn_deprecated_argument(...)`:
  one spelling for retiring public API,
  emitting a `DeprecationWarning` that names the replacement and the removal
  version. Nothing is deprecated yet; the mechanism exists so the first 1.x
  deprecation has a house style.
- `tests/unittests/test_public_api.py` snapshots the entire public surface,
  inherited methods and full signatures included, against
  `tests/unittests/golden/public_api.txt`.
- `tests/unittests/test_package_exports.py` enforces that each layer package
  re-exports every public name its submodules define.
- `tests/integration/` builds every project under `examples/` from its real
  `cmakelessfile.py` and checks the generated CMake stays target-centric. The
  two build tests carry an `integration` marker and are deselected from a
  plain `pytest`, so the default run stays fast; CI builds the examples in a
  dedicated per-OS job.
- Shell completion for the CLI: `cmakeless --install-completion`.

- Repository governance scaffolding: issue forms
  (`.github/ISSUE_TEMPLATE/{bug_report,feature_request,documentation}.yml`
  plus `config.yml`), `.github/PULL_REQUEST_TEMPLATE.md`,
  `.github/dependabot.yml` (uv + GitHub Actions, weekly), and
  `.github/CODEOWNERS`.
- `CODE_OF_CONDUCT.md` (Contributor Covenant v2.1) and `SECURITY.md` at the
  repository root.
- A documentation site: `docs/*.md` is now built with MkDocs (Material
  theme, `mkdocs.yml` at the repo root, new `docs` optional-dependency
  group) and deployed to GitHub Pages via `.github/workflows/docs.yml` on
  every push to `main`; pull requests get a build-only `mkdocs build
  --strict` gate.
- `benchmarks.yml` now writes machine-readable JSON results per matrix cell
  and a new `publish-results` job opens a pull request filling in
  `docs/benchmarks.md`'s `_to fill_` cells automatically, instead of
  requiring a manual copy-paste. `benchmarks/update_benchmarks_table.py` is
  the new script that does the table rewrite.

### Changed

- **The license is now Apache-2.0** (previously MPL-2.0). `LICENSE` carries the
  canonical text and a new root `NOTICE` names the copyright holder.
  `pyproject.toml` declares `license = "Apache-2.0"` and `license-files`.
  `CONTRIBUTING.md` gained an inbound=outbound clause (Apache-2.0 section 5);
  no CLA is required. Per-file license headers were removed: the root `LICENSE`
  and `NOTICE` are now the single authoritative statement of terms.
- **The CLI is built on Typer instead of argparse.** Every verb, flag, short
  flag, output string, and exit code is unchanged, and `main(argv)` keeps its
  signature, so the existing CLI test suite passes untouched. Help text now
  comes from each command's docstring. `--version` remains an eager top-level
  option.
- `typer` is now CMakeless's one runtime dependency, and the only module that
  imports it is `cli.py`, so `import cmakeless` in a build description still
  pulls in nothing but the standard library. `docs/ARCHITECTURE.md` was updated
  to state that boundary instead of the previous zero-dependency claim.
- `cmakeless.__all__` now also carries the public names defined in
  underscore-prefixed modules, so no public name has to be reached through a
  submodule: `BUILD_SCRIPT_NAME`, `CMAKE_MINIMUM_VERSION`,
  `CXX_MODULES_MINIMUM_VERSION`, `MIN_PYTHON_VERSION`,
  `CMAKELESS_SYSTEM_NAME_VAR`, `CMAKELESS_SYSTEM_PROCESSOR_VAR`, `gil_enabled`,
  and `parallel_map`, alongside the new deprecation helpers.
- Every layer package's `__init__.py` now re-exports its submodules' full
  public surface. `cmakeless.api` previously claimed to do this and omitted
  `check_file_reference`, `check_module_path`, and `DEFAULT_BUILD_DIR_NAME`;
  `cmakeless.deps`, `cmakeless.driver`, `cmakeless.emitter`, and
  `cmakeless.model` each omitted between one and eleven names.
- `cmakeless.deps`' two colliding `MANIFEST_NAME` constants are now
  `CONAN_MANIFEST_NAME` and `VCPKG_MANIFEST_NAME`. Both are private machinery,
  not public API.
- `Development Status` classifier moved from `4 - Beta` to
  `5 - Production/Stable`.

- `.github/workflows/ci.yml` split into `.github/workflows/lint.yml`
  (ruff + mypy, single OS/Python) and `.github/workflows/tests.yml` (the
  existing 3-OS x 2-Python pytest matrix + Codecov upload), giving
  independently badgeable Lint/Tests/Docs status checks in `README.md`.
- `pyproject.toml`'s `[tool.ruff.lint] select` now includes the `D1xx`
  missing-docstring codes (`D100`-`D107`), enforcing at the linter level a
  rule the codebase already satisfied via `tests/unittests/
  test_code_standards.py`.

### Fixed

- **Custom-command arguments are now quoted individually in the generated
  CMake.** An argument containing a backslash (any absolute Windows path, such
  as `sys.executable`), a space, or a quote previously reached CMake's parser
  raw, producing a syntax error or silently splitting into several arguments.
  `VERBATIM` governs how CMake hands arguments to the shell and never protected
  the CMake-language parse itself. Variable references such as
  `${CMAKE_COMMAND}` still expand.
- `examples/09_build_language` invoked a bare `python`, which resolves to the
  Microsoft Store stub on Windows and does not exist on Linux images that ship
  only `python3`. It now uses `sys.executable`. Found by the new integration
  suite on its first run.
- **A project building a Python module or a shared library now compiles
  everything position-independent.** Targets CMakeless owns already carried
  `POSITION_INDEPENDENT_CODE`, but a dependency built through `FetchContent`
  is a subproject whose properties CMakeless cannot set, so its static archive
  compiled without `-fPIC` and then failed to link into the shared object.
  On Linux that made any Python-module project with a fetched dependency
  unbuildable. `set(CMAKE_POSITION_INDEPENDENT_CODE ON)` is now emitted, and
  only when the project actually builds something shared, so a project of
  static libraries and executables emits the same bytes as before.
- `CONTRIBUTING.md`'s clone command referenced the wrong repository
  (`cmakeless/cmakeless` instead of `bbalouki/cmakeless`).
- Broken relative links to `CONTRIBUTING.md` in `docs/FEATURES.md` and
  `docs/ROADMAP.md` (missing `../`), which would otherwise fail the new
  `mkdocs build --strict` docs gate.

### Docs

- `docs/FEATURES.md` gained section 13, C++20 Modules, and shell completion in
  section 8.
- `docs/cookbook.md` gained three module recipes; `docs/migration.md` lists
  module installation and `import std` among what has no equivalent yet.
- `docs/ARCHITECTURE.md`: the dependency rule, the repository layout, the
  Template Method description, and the public-API paragraph now describe the
  frozen, enforced surface.
- `README.md`: Apache-2.0 badge and license section, a modules row in the
  feature tour, the requirements section, and a production-ready FAQ answer.
- `docs/ROADMAP.md` records Phase 5.6 as shipped, with its deferred items.

## [0.5.5]

The beta release: documentation and quality debt closed out before v1.0's
stability promise (see ROADMAP.md Phase 5.5). CMakeless moves from alpha to
beta with this release.

### Added

- **`project.cmake_globals(toolchain=...)`**: a `CMakeGlobals` object exposing
  every CMake variable a real, throwaway configure defined, as attributes, so
  `if hasattr(cmake, "ANDROID"): app.link(...)` can check the compiler, the
  architecture, or anything else CMake itself knows, before a single line of
  `CMakeLists.txt` is emitted. `hasattr(...)` mirrors CMake's
  `if(DEFINED ...)`, not `if(...)`: `WIN32`/`APPLE`/`ANDROID` and friends are
  only ever set, never defined-and-false. The probe runs a single throwaway
  `project()` configure (platform/compiler variables need a real configure,
  unlike `include()`'s reflection, which can often stay in script mode), and
  an optional `toolchain=` argument answers the question under a specific
  cross-compilation target, generated through the same `emit_toolchain()`
  the real build uses; results are cached per toolchain. New
  `src/cmakeless/driver/globals.py` (the probe) and
  `src/cmakeless/api/globals.py` (the `CMakeGlobals` wrapper), both re-exported
  from the top-level `cmakeless` package.
- **An error-message golden-file test suite** (`tests/unittests/errors/`):
  one representative case per error class (`ConfigurationError`,
  `DependencyError`, `ToolchainError`, `CMakeError`), snapshotting the
  highest-value multi-line and dynamic-listing messages, so a diagnostic
  regression fails CI the same way a regression in emitted CMake already
  does.
- **`.github/workflows/benchmarks.yml`**: a `workflow_dispatch` job matrixed
  across Windows/Linux/macOS and CPython 3.13/3.14t (free-threaded), so
  future benchmark refreshes are a button press, not a manual re-run.

### Fixed

- `benchmarks/bench_presets.py` called `Project._configure_one()` with the
  wrong argument count after that method gained a `provider` parameter;
  the script now resolves the model and provider once and passes both
  through, matching the real pipeline.

### Docs

- `INTRODUCTION.md`, `FEATURES.md`, `ARCHITECTURE.md`, and `ROADMAP.md` moved
  from the repository root into `docs/`; every cross-reference across the
  repository (`README.md`, `CONTRIBUTING.md`, `docs/index.md`,
  `benchmarks/README.md`, and the moved files' own cross-links) was updated
  to match.
- `README.md` rewritten: a distinct voice from `INTRODUCTION.md` rather than
  a summary of it, an explicit "CMakeless is not a build system" callout
  near the top, every workflow example led by `cmakeless build` rather than
  `python cmakelessfile.py`, the license section corrected from a stale
  "MIT" to the actual MPL-2.0, and the FAQ's alpha-software line updated for
  beta status.
- New `docs/tutorial.md` (a ten-minute, linear first project),
  `docs/cookbook.md` (task-oriented recipes, including the private
  dependency mirror and ARM cross-compilation examples named in the
  roadmap), and `docs/migration.md` (an idiom mapping table and a worked
  conversion example for existing raw-CMake projects); all three linked
  from `docs/index.md`.
- `docs/FEATURES.md` gained a "Querying any CMake variable" subsection;
  `docs/ARCHITECTURE.md`'s public API table and repository layout diagram
  were reconciled against the current `cmakeless.__all__` and `docs/`
  layout; a stale "targets Python 3.13+" line was corrected to match the
  project's actual 3.12+ floor.
- `docs/benchmarks.md`'s Windows/CPython 3.13 numbers were refreshed by a
  real local run; Linux, macOS, and free-threaded rows are sourced from the
  new `benchmarks.yml` workflow going forward.
- New `examples/12_cmake_globals` demonstrates `project.cmake_globals()`;
  `examples/README.md` updated to match.

## [0.5.4]

The portability release: the industries-readiness work (gaming, finance,
engineering, aerospace), a curated cross-compilation toolchain gallery,
supply-chain tooling for zero-network builds, static-analysis wiring, and a
one-command environment check (see ROADMAP.md Phase 5.4).

### Added

- **A curated `Toolchain` gallery**: `Toolchain.arm_none_eabi(cpu=...)` (bare-metal
  ARM), `Toolchain.ios(platform=..., deployment_target=...)`, `Toolchain.android(ndk=...,
abi=..., platform=...)`, and `Toolchain.emscripten(emsdk=...)`, each building on the
  existing `Toolchain` primitives (a compiler/system-name description, or a
  wrapped SDK toolchain file) with the project's signature helpful errors:
  `abi`/`platform` enum typos are rejected immediately, at the call site;
  filesystem existence of a wrapped SDK file is checked at freeze time, same
  as `Toolchain.from_file()`. Android and Emscripten wrap the NDK's/SDK's own
  toolchain file, seeded with the extra cache variables it expects
  (`ANDROID_ABI`, `CMAKE_OSX_SYSROOT`, ...) via a small generated wrapper.
- **`cmakeless sbom --format cyclonedx|spdx`**: a CycloneDX 1.5 or SPDX 2.3
  bill of materials generated straight from `cmakeless.lock`'s already-complete
  dependency inventory, no network or re-resolution required.
- **`cmakeless vendor`**: downloads every locked dependency's archive,
  verifies it against its locked SHA256, and records the local copy in the
  new `cmakeless.mirror.json`, so a later `--offline` build resolves each
  vendored package from disk automatically.
- **`--offline`**: disallows network access during dependency resolution.
  The default `find_package`-then-`FetchContent` backend resolves from the
  lockfile, the mirror map, or a registry-curated hash, raising a clear
  `DependencyError` naming `cmakeless vendor` as the fix when none is
  available; the vcpkg backend checks that its manifest is already installed
  into `vcpkg_installed` before letting configure run; the Conan backend
  passes `--build=never` instead of `--build=missing`, so Conan itself fails
  loudly on anything not already in its local cache. The mirror substitution
  is applied only for emission, never written back into `cmakeless.lock`,
  which keeps recording the canonical upstream pin.
- **`project.lint(clang_tidy=True, iwyu=False)`** and the matching
  **`target.lint(...)`** override: wires `CXX_CLANG_TIDY`/`CXX_INCLUDE_WHAT_YOU_USE`
  per compiled target. The project-wide setting applies to every target that
  has not called its own `lint()` (which always wins, including calling it
  with both arguments `False` to opt a specific target out); header-only
  libraries are silently skipped, since they compile nothing. Both accept
  `True` for the tool's bare default command, or a sequence for extra
  arguments (for example `["clang-tidy", "-checks=-*,modernize-*"]`).
- **`cmakeless doctor`**: a standalone verb (no `cmakelessfile.py` required)
  that checks `cmake`'s presence and version, the auto-selected generator,
  `ccache`/`sccache`/`vcpkg`/`conan` on `PATH`, and network reachability,
  printing exactly what a new machine is missing.
- `Dependencies` joins the public API (it was already the return type of
  `project.dependencies`, but missing from `cmakeless`'s own top-level import
  surface).

### Docs

- `FEATURES.md`, `README.md`, `docs/index.md`, and `examples/README.md`
  updated for the new surface; `examples/11_portability` demonstrates the
  toolchain gallery, `project.lint(...)`, and the `doctor`/`sbom`/`vendor`/
  `--offline` workflow end to end.

## [0.5.3]

The interop unlock: reflect a `.cmake` file or a built-in CMake module through
real CMake, call what it defines, and read the resolved toolchain back after
configure, closing the last gap the `raw_cmake()` escape hatch never
covered (see ROADMAP.md Phase 5.3).

### Added

- **`project.include(path)` / `project.include_module(name, module_path=...)`**:
  reflected includes. Calling either runs real CMake immediately (script
  mode first, falling back to a throwaway configure for the commands script
  mode rejects, such as `add_library()`) to discover the include's
  functions, macros, and variables, and a second, best-effort throwaway
  configure to discover any targets it declares. This is the one exception
  to "generating `CMakeLists.txt` never needs CMake": there is no honest way
  to know what a `.cmake` file defines without running CMake on it, and
  never a hand-written CMake-language parser.
- **`CMakeModule.call(function, *args)`**: validates `function` against the
  include's own discovered functions (case-insensitively, matching CMake)
  before recording it, raising `ConfigurationError` immediately for an
  unknown one; calls are emitted right after the `include()`, in the exact
  order declared, since (unlike `add_command()`/`add_custom_target()`) a
  CMake function call's side effects can be order-dependent.
- **`CMakeModule.variable(name)`**: reads one discovered variable's resolved
  value back into Python, the "read variables from Python" half of the
  original idea this phase carries over from.
- **`project.cmake_info()`**: a post-configure read of the resolved
  generator, compiler ID/version per language, system name/processor, and
  this project's own declared `project.option()`s' final values (after any
  `-D` override or preset `options=` override), via the same CMake File API
  pattern `targets_info()` already uses, no `--trace-expand` and no text
  scraping.
- **The curated dependency registry grew from ten packages to over forty**,
  spanning general-purpose (Abseil, Protobuf, gRPC, OpenSSL, Eigen, ...),
  gaming (SDL2, GLFW, Vulkan, Dear ImGui, ...), and finance/engineering
  staples (QuantLib, OpenCV, Ceres, PROJ, ...); the registration mechanism
  from Phase 5.0 was always the seed, not the ceiling.

### Fixed

- **`targets_info()` (and the new `include()`/`include_module()` target
  discovery) now sees interface, alias, and imported targets.** CMake's
  File API codemodel lists targets with no build rules under a separate
  `abstractTargets` array; only compiled targets were being read before,
  so an `INTERFACE` library or an imported target never appeared.

### Docs

- `FEATURES.md`, `README.md`, and `docs/index.md` updated for the new
  surface; `examples/10_cmake_interop` demonstrates all three calls end to
  end.

## [0.5.2]

### Changed

- **Breaking: `add_python_module()`'s generated `find_package(Python ...)` no
  longer tracks whichever interpreter happens to invoke `cmakeless`.** That
  behavior made the generated `CMakeLists.txt` non-deterministic across
  machines: the same `cmakelessfile.py` emitted a different minimum Python
  version depending on who ran it, violating the emitter's own "same model
  in, byte-identical output out" contract. It now defaults to CMakeless's own
  supported floor (3.12) and accepts an explicit `python_version="3.13"`
  override; a project with several Python modules requesting different
  floors emits the highest one, since `find_package(Python X.Y ...)` already
  means "X.Y or newer."

## [0.5.0]

The language unlock: options, typed conditions, and custom build steps:
the last things standing between "a nicer way to write the easy 90% of
CMake" and the full power of CMake, in Python, with types and a debugger.

### Changed

- **Breaking: the default build description filename is now `cmakelessfile.py`**
  (was `build.py`). `cmakeless.py` was considered and rejected: on a
  case-insensitive filesystem (Windows, macOS) it would collide with the
  installed `cmakeless` package, making `from cmakeless import Project`
  inside the script resolve to itself. `cmakelessfile.py` names the tool the
  way `Dockerfile`/`Jenkinsfile` do, with no such collision. Since the
  project has not published a stable release yet, there is no migration
  path: rename `build.py` to `cmakelessfile.py` in existing projects.
- **Breaking: the Python floor is now 3.12** (was 3.13). IMPROVEMENTS.md
  originally suggested 3.10 for the widest possible reach, but the codebase
  already uses PEP 695 syntax (`type X = ...` aliases, `def f[T](...)`
  generics) introduced in 3.12; keeping the floor at 3.12 avoids rewriting
  that syntax while still covering most current LTS/CI base images. CI now
  tests 3.12 and 3.13 across all three OSes.
- **Breaking: `target.compile_options(..., when=...)` now accepts a `When`
  condition** (see Added, below), or the pre-existing `"gcc|clang"`-style
  compiler string, kept as sugar. The underlying model field is
  `when: WhenModel | None`, replacing `compilers: tuple[str, ...]`.
- **Breaking: `DependencyProvider.pre_configure()`/`.toolchain_args()` now
  require a `build_type` argument.** Fixes the Conan adapter silently
  installing Release dependencies under a Debug preset (IMPROVEMENTS §2.2):
  the active preset's (or `project.optimize`'s) build type now flows all the
  way through to `conan install -s build_type=...`.
- ccache/sccache are now wired for Unix Makefiles and Ninja Multi-Config too,
  not just Ninja (IMPROVEMENTS §2.6); new generator shorthands `"ninja-multi"`,
  `"make"`, and `"xcode"` join `"ninja"` and `"vs"`.
- `find_package(Python ...)` now requests the interpreter actually running
  CMakeless, not a hard-coded `3.13` (IMPROVEMENTS §2.5).

### Added

- **`When` conditions** (SUGGESTIONS §2.2): `When.platform(...)`,
  `When.compiler(...)`, `When.config(...)`, and `When.option(...)`,
  composable with `&`/`|`/`~`, rendered as CMake generator expressions.
  Wired into `define()`, `compile_options()`, and the new `link_options()`.
- **Project options** (IMPROVEMENTS §2.3, SUGGESTIONS §2.1):
  `project.option(name, default=..., help=..., type=...)` declares a typed
  CMake cache variable, discoverable with the new `cmakeless options` verb
  (lists every declared option without building anything) and usable in
  `When.option(...)`.
- **Expanded presets**: `Preset(options={...}, env={...}, inherits="base")`
  so a preset can set cache-variable overrides, an environment block, and
  inherit from another preset (IMPROVEMENTS §2.3), validated the same way
  toolchain references already are.
- **Custom build steps** (SUGGESTIONS §1): `project.add_command(output=[...],
command=[...], depends=[...], comment=...)` for code-generation and
  asset-cooking steps, and `project.add_custom_target(name, command=[...],
depends=[...])` for always-run targets (lint, docs). A command's output
  feeds a target's `add_sources()` directly; an output nothing consumes is a
  soft freeze-time warning, not a build error.
- **Target vocabulary completion** (IMPROVEMENTS §2.4): `target.include_dirs(...)`
  (private include directories on any target kind, closing the gap next to
  `Library(public_headers=...)`), `target.link_options(...)` (mirrors
  `compile_options()`), a per-target `cpp_std` override, and
  `target.pch = [...]`/`target.unity = True` for precompiled headers and
  unity builds, retiring the `raw_cmake()` workaround the escape hatch's
  own docstring used to demonstrate.
- **An extensible dependency registry** (IMPROVEMENTS §2.1):
  `cmakeless.register_dependency(name, RegistryEntry(...))` registers or
  overrides one package, and installed plugin distributions can contribute
  entries via the `"cmakeless.registry"` entry-point group. The curated list
  itself stays the same ten packages for now; growing it from vcpkg/Conan
  metadata at scale is future work (see ROADMAP.md sub-phase 4.4).

### Docs

- `ROADMAP.md`'s Phase 4 is now followed by sub-phases 4.1 to 4.3 (this
  release) and 4.4 to 4.6 (planned: the interop unlock, the portability
  release, and documentation/quality debt, see ROADMAP.md for what each
  covers).
- `FEATURES.md` and `README.md` updated throughout for the new surface.

## [0.4.1]

Sensible defaults, the escape hatch, and a release pipeline: the polish that
makes the interop and quality-of-life work land in a real project.

### Changed

- **Default binding backend is now pybind11** (was nanobind):
  `add_python_module(name, sources)` builds a pybind11 extension unless you pass
  `binding="nanobind"`. This is a behavior change for callers that relied on the
  implicit default.
- **Default test framework is now GoogleTest** (was Catch2):
  `add_test(name, sources)` fetches and links GoogleTest unless you pass
  `framework="catch2"` (or `"doctest"`/`"none"`). Also a behavior change for the
  implicit default.

### Added

- **The escape hatch (FEATURES section 9), now implemented**:
  `target.raw_cmake("...")` emits a verbatim CMake snippet after the target is
  defined, and `project.raw_cmake_file("cmake/extra.cmake")` includes an existing
  CMake file near the top of the generated `CMakeLists.txt`. Both are fenced with
  a comment naming their `cmakelessfile.py` origin; `raw_cmake_file` paths are validated
  to exist inside the project root at freeze time.
- **Project-level `optimize` and `lto`** (FEATURES section 3): `project.optimize =
"release"` and `project.lto = True` set the default (no-preset) build type and
  interprocedural optimization. Both are emitted behind CMake guards, so an active
  preset always wins.
- **A tag-driven release workflow** (`.github/workflows/release.yml`): pushing a
  `v*` tag builds the sdist and wheel, publishes to PyPI via Trusted Publishing
  (OIDC, no stored token), and cuts a GitHub Release from the matching changelog
  section. The pushed tag is checked against `_version.py`.

### Docs and examples

- Rewrote `README.md` into a fuller, discoverable front door: the philosophy,
  a concrete end-to-end workflow, a feature tour, and an ecosystem comparison.
- Reworked `examples/07_python_module` into a real pybind11 module (a `Vec2`
  type with operators, properties, and C++-to-Python exception translation),
  and added `examples/08_capstone`: one `cmakelessfile.py` shipping a library as a CLI,
  a GoogleTest suite, and a pybind11 module, with presets, install/export, CPack,
  and a live Observer.
- Corrected the project URLs to `github.com/bbalouki/cmakeless`.

## [0.4.0]

Interop and parallelism: the differentiators. A pybind11 project migrates its
binding build to one `add_python_module` call, and multi-preset configure runs
concurrently.

### Added

- **Python and C++ interop**: `project.add_python_module(name, sources,
binding="nanobind")` builds a C++ extension with nanobind or pybind11. The
  binding backend is acquired like any dependency (pinned in `cmakeless.lock`),
  the module is built against the invoking interpreter's development headers,
  `.pyi` stubs are generated for nanobind, and after `cmakeless build` the
  module is copied into the current environment, so `import <name>` works
  immediately.
- **Observer event API**: `project.add_observer(observer)` registers a
  consumer that receives a `StepStarted`/`StepFinished`/`StepFailed` event for
  every configure, build, test, install, and package step, so IDE extensions
  and CI log formatters are listeners rather than special cases. The console
  display is now just the default `ConsoleObserver`. `Observer`, `BuildEvent`,
  and the event classes join the public API.
- **CMake File API**: `project.targets_info()` configures the build and returns
  it as `TargetInfo` objects (name, type, artifacts, sources, dependencies),
  read from CMake's File API rather than scraped from text.
- **Free-threaded parallelism, measured**: `project.configure_presets()`
  configures every preset concurrently, each into its own build tree, over one
  lock-free frozen model. A reproducible `benchmarks/` harness and published
  numbers for parallel dependency resolution and multi-preset configure live in
  [docs/benchmarks](docs/benchmarks.md).
- `PythonModule`, `Observer`, `BuildEvent`, `StepStarted`, `StepFinished`,
  `StepFailed`, `ConsoleObserver`, and `TargetInfo` join the public API;
  `cmakeless.api` now re-exports the full layer-1 surface. Registry entries for
  pybind11 and nanobind.
- A new runnable project, `examples/07_python_module`.

## [0.3.0]

Quality of life: everything that turns "it builds" into "it ships". A
library author can build, test (sanitized), install, and package a release
on CI using only `cmakelessfile.py`.

### Added

- **Testing as a verb**: `project.add_test(name, sources, framework=...)`
  with Catch2, GoogleTest, and doctest auto-integration (the framework is
  acquired like any dependency and pinned in `cmakeless.lock`), CTest
  registration with per-case discovery, and shared-library tests that run
  on Windows without PATH rituals. `cmakeless test` builds and runs the
  suite; `framework="none"` registers a plain pass/fail executable.
- **Sanitizers**: `target.sanitize = ["address", "undefined"]` applied to
  compile _and_ link (the half-applied-sanitizer bug is not reproducible
  through this API), translated per compiler, and rejected loudly where
  unsupported. `cmakeless test --sanitize=address` runs the suite under a
  sanitizer in its own build tree.
- **`Preset` API**: `project.add_preset(Preset("release",
optimize="release", lto=True))` generates `CMakePresets.json` (with
  build and test presets), so CLion, Visual Studio, and VS Code pick the
  configurations up natively. Every preset gets its own out-of-source
  build tree under `build/<name>`; `--preset` works on build, configure,
  test, install, and package.
- **`Toolchain` API**: `Toolchain.from_file(...)` wraps existing toolchain
  files unchanged; `Toolchain(name, compiler=..., system_name=...)`
  generates simple cross-compilation files under `cmake/toolchains/`.
  Presets reference toolchains by name.
- **Install and packaging**: `project.install(target, headers=True)` emits
  GNUInstallDirs-correct install rules, export sets, and
  `Config.cmake`/`ConfigVersion.cmake` generation so other CMake users can
  `find_package()` the result; `project.package(formats=["zip", "deb"])`
  configures CPack. New `cmakeless install --prefix ...` and `cmakeless
package` verbs.
- **Tooling by default**: `compile_commands.json` is always exported and
  copied to the project root; ccache/sccache are auto-detected and wired
  as the compiler launcher on Ninja builds (opt out with `project.cache =
False`).
- `Preset`, `Toolchain`, and `Test` join the public API. Curated registry
  pins for the default test framework versions (catch2 3.5.4, googletest
  1.14.0, doctest 2.4.11), so test projects resolve without network.
- Two new runnable projects: `examples/05_testing` and `examples/06_ship`.

## [0.2.0]

Dependencies: `app.depends("fmt/10.2.1")` works through four backends, and
resolution is reproducible from the lockfile alone.

### Added

- **`target.depends("name/version")`**: one line per external package, with
  `components=` for packages like boost and `public=` visibility. Escape
  hatches (`url=`, `sha256=`, `cmake_name=`, `targets=`) make any package
  usable, not just the built-in registry's.
- **Built-in package registry**: the folklore raw CMake makes you memorize
  (`fmt::fmt` is not `fmt`, googletest is `GTest`, the vcpkg port of
  nlohmann_json is `nlohmann-json`) curated for fmt, spdlog, catch2,
  doctest, googletest, nlohmann_json, zlib, and boost.
- **The default acquisition strategy**: emitted CMake tries `find_package`
  first and falls back to `FetchContent` pinned by URL and SHA256, so the
  generated file stays standalone.
- **`cmakeless.lock`**: byte-deterministic JSON lockfile written on every
  resolution; a complete lockfile resolves with zero network. Refresh it
  with `project.dependencies.lock()` or the new `cmakeless lock` verb.
- **`find_package` backend** (`project.package_manager = "find_package"`):
  system packages only, version-checked, no source fetches.
- **vcpkg backend** (`project.package_manager = "vcpkg"`): generates
  `vcpkg.json` (with `builtin-baseline` and version constraints when
  available) and wires the vcpkg toolchain file into the configure step.
- **Conan 2 backend** (`project.package_manager = "conan"`): generates
  `conanfile.txt`, runs `conan install` before configure, and wires the
  generated toolchain file.
- **Parallel resolution**: dependencies resolve in one thread each,
  correct on GIL builds and fast on free-threaded ones; completion order
  never leaks into the emitted files or the lockfile.
- `Dependency` joins the public API; `DependencyError` is now raised.
- A fourth runnable project, `examples/04_dependencies`.

## [0.1.0]

The MVP: a small self-contained C++ project can use CMakeless instead of
hand-written CMake.

### Added

- **Full target set**: `Library` targets ("static", "shared", "header_only")
  next to `Executable`, with public header directories, correct
  `PUBLIC`/`PRIVATE`/`INTERFACE` visibility, position-independent code, and
  Windows export handling via `generate_export_header` for shared libraries.
- **The link graph**: `target.link(...)` with `public=` visibility on
  library-to-library links, `INTERFACE` chosen automatically for header-only
  libraries, and link-cycle detection at freeze time that names the cycle.
- **Compile settings**: `warnings` presets ("strict", "default", "none")
  translated per compiler, `target.define(...)`, and
  `target.compile_options(..., when="gcc|clang")` guards.
- **Glob sources**: patterns like `src/*.cpp` are expanded and validated in
  Python; a pattern matching zero files is a `ConfigurationError`.
- **Subprojects**: `project.add_subproject(path)` composes self-contained
  child projects (their own `cmakelessfile.py`); every generated file is standalone.
- **Driver**: generator selection ("ninja", "vs", or any raw CMake `-G`
  name) and error translation that parses CMake, GCC/Clang, MSVC, and linker
  failures into structured diagnostics on `CMakeError`.
- **Emitter contract**: byte-deterministic output enforced by golden-file
  tests.
- **CLI**: `cmakeless configure`, `cmakeless clean`, and `cmakeless init`
  scaffolding next to `cmakeless build`.
- Three runnable projects under `examples/`, smallest first, and a seeded
  `docs/` landing page.

## [0.0.1]

Phase 0: the walking skeleton through all four layers.

### Added

- Walking skeleton through all four layers (API, model, emitter, driver).
- `Project` and `Executable` public API; `project.build()` freezes, validates,
  emits `CMakeLists.txt`, and drives CMake configure + build.
- Freeze-time validation: missing source files are reported as
  `ConfigurationError` before CMake ever runs.
- `cmakeless build` CLI and `python -m cmakeless`; `python cmakelessfile.py` works as
  a first-class entry point.
- Exception hierarchy: `CmakelessError` with `ConfigurationError`,
  `DependencyError`, `ToolchainError`, and `CMakeError`.
