# CMakeless Roadmap

From an empty repository to a v1.0 that a team can bet a product on. The ordering rule is simple: **most basic first, and every phase ends with something a real user can run.** Feature details live in [FEATURES](FEATURES.md); the layer vocabulary (API, model, emitter, driver) comes from [ARCHITECTURE](ARCHITECTURE.md).

Versioning follows Semantic Versioning 2.0.0 throughout: breaking API changes bump the minor version pre-1.0 and the major version after, and every release updates `CHANGELOG.md`.

## Timeline at a Glance

| Phase | Release | Theme                                                                             |
| ----- | ------- | --------------------------------------------------------------------------------- |
| 0     | none    | Walking skeleton                                                                  |
| 1     | v0.1    | MVP: real projects build                                                          |
| 2     | v0.2    | Dependencies                                                                      |
| 3     | v0.3    | Quality of life: tests, presets, install                                          |
| 4     | v0.4    | Interop and parallelism                                                           |
| 5.0 to 5.2 | v0.5 | The language unlock: mechanical fixes, options and conditions, custom build steps |
| 5.3   | v0.5.3  | The interop unlock                                                                |
| 5.4   | v0.5.4  | The portability release                                                           |
| 5.5   | v0.5.5  | Documentation and quality debt                                                    |
| 5.6   | v1.0    | Stability promise: C++20 modules, frozen API, Apache-2.0, Typer CLI               |
| 6     | v1.1    | Every language, every linker                                                      |
| 7     | v1.1    | Ship it                                                                           |
| 8     | v1.1    | Evidence                                                                          |
| 9     | v1.1    | A way in                                                                          |
| 10    | v1.1    | Quality verbs                                                                     |
| 11    | v1.1    | Scale                                                                             |
| 12    | v1.1    | Ecosystem formats                                                                 |
| 13    | v1.2    | Testable descriptions and Conan recipes                                           |
| 14    | v1.3    | One toolchain: checks, docs, profiling, doctor, and an agent skill                |

Scope is the fixed variable, order is the promise.

```mermaid
flowchart LR
    P0["Phase 0<br/>Walking skeleton"] --> P1["Phase 1 · v0.1<br/>MVP"]
    P1 --> P2["Phase 2 · v0.2<br/>Dependencies"]
    P2 --> P3["Phase 3 · v0.3<br/>Tests, presets, install"]
    P3 --> P4["Phase 4 · v0.4<br/>Interop & parallelism"]
    P4 --> P50["Phase 5.0 · v0.5<br/>Mechanical fixes"]
    P50 --> P51["Phase 5.1 · v0.5.1<br/>Language unlock"]
    P51 --> P52["Phase 5.2 · v0.5.2<br/>Custom build steps"]
    P52 --> P53["Phase 5.3 · v0.5.3<br/>Interop unlock"]
    P53 --> P54["Phase 5.4 · v0.5.4<br/>Portability"]
    P54 --> P55["Phase 5.5 · v0.5.5<br/>Docs & quality debt"]
    P55 --> P56["Phase 5.6 · v1.0<br/>Stability promise"]
    P56 --> P6["Phase 6<br/>Every language"]
    P6 --> P7["Phase 7<br/>Ship it"]
    P7 --> P8["Phase 8<br/>Evidence"]
    P8 --> P9["Phase 9<br/>A way in"]
    P9 --> P10["Phase 10<br/>Quality verbs"]
    P10 --> P11["Phase 11<br/>Scale"]
    P11 --> P12["Phase 12 · v1.1<br/>Ecosystem formats"]
    P12 --> P13["Phase 13 · v1.2<br/>Testable descriptions"]
```

Every phase gates the next: nothing in Phase _N_ + 1 starts until Phase _N_'s exit criterion is met, so the diagram above is also the dependency graph, not just a calendar.

---

## Phase 0: Walking Skeleton

The thinnest possible slice through all four layers, proving the architecture before investing in it.

- Repository scaffold: src-layout, `pyproject.toml` (zero runtime deps), pytest wiring under `tests/unittests/`, ruff + mypy, GitHub Actions running on Windows, Linux, macOS from day one.
- Model: `ProjectModel` and `ExecutableModel` frozen dataclasses, freeze-time validation of source existence.
- Emitter: generate a correct, modern `CMakeLists.txt` for a single executable.
- Driver: run `cmake` configure + build, surface exit codes as `CMakeError`.
- CLI: `cmakeless build` and `python cmakelessfile.py` both compile a hello-world.

**Exit criterion:** a newcomer clones the repo, writes a 5-line `cmakelessfile.py`, and gets a running binary on all three OSes.

## Phase 1: MVP, v0.1

The features without which nothing is real. After this phase, a small self-contained project (no external deps) uses CMakeless instead of hand-written CMake.

- Full target set: `Executable`, `Library` (static, shared, header-only) with correct visibility propagation and Windows export handling.
- The link graph: `target.link(...)`, `public=` visibility, cycle detection at freeze time.
- Compile settings: `cpp_std`, `warnings` presets per compiler, `define()`, `compile_options()` with `when=` guards.
- Emitter contract enforced: deterministic output, golden-file tests comparing generated CMake byte-for-byte.
- Driver: error translation (parse compiler/CMake failures into structured `CMakeError`), Ninja and Visual Studio generators.
- Subprojects (Composite) with isolated scopes.
- `cmakeless init` scaffolding; first three `examples/` projects.
- Documentation site seeded from these five documents.

**Exit criterion:** the CMakeless examples and at least one real third-party hobby project build with zero raw CMake written.

## Phase 2: Dependencies, v0.2

The phase that decides adoption, sequenced by backend difficulty:

1. `find_package` adapter (system packages) with version checking.
2. `FetchContent` adapter with pinned hashes; the `find_package`-then-fetch fallback strategy.
3. `cmakeless.lock` lockfile: deterministic resolution for CI and teammates.
4. vcpkg adapter (manifest generation, toolchain wiring).
5. Conan 2 adapter.
6. Parallel resolution using a thread pool (correct on GIL builds, fast on free-threaded builds).

**Exit criterion:** `app.depends("fmt/10.2.1")` works on all three OSes through at least three of the four backends, and resolution is reproducible from the lockfile alone.

## Phase 3: Quality of Life, v0.3

Everything that turns "it builds" into "it ships":

- Testing verb: `add_test` with Catch2/GoogleTest/doctest auto-integration, CTest registration, `cmakeless test` with per-case discovery.
- Sanitizer presets (`sanitize=["address", "undefined"]`) applied to compile and link, validated per compiler.
- `Preset` API generating `CMakePresets.json`; per-preset out-of-source build trees.
- `Toolchain` API: wrap existing toolchain files, generate simple cross-compilation ones.
- Install and packaging: `project.install(...)`, export sets, `Config.cmake` generation, CPack formats.
- `compile_commands.json` always-on plumbing; ccache/sccache auto-detection.

**Exit criterion:** a library author can build, test (sanitized), install, and package a release on CI using only `cmakelessfile.py`.

## Phase 4: Interop and Parallelism, v0.4

The differentiators:

- `add_python_module(...)` with nanobind and pybind11 backends, stub generation, current-environment installation.
- Free-threaded Python exploitation measured, not assumed: benchmarks for parallel dependency resolution and multi-preset configuration; published numbers.
- Observer event API stabilized for third-party progress consumers (IDE extensions, CI formatters).
- CMake File API integration completed: `project.targets_info()` returns the fully configured build as Python objects.

**Exit criterion:** a pybind11-based project migrates its entire binding build to one `add_python_module` call, and multi-preset configure shows measurable wall-clock wins on free-threaded 3.14.

## Phase 5.0: Mechanical Fixes and Extensibility, v0.5

Bugs and gaps in what already shipped, closed before any new language surface lands on top of them:

- Dynamic Python version in generated `find_package(Python ...)` calls, tracking the interpreter that is actually running CMakeless instead of a hard-coded constant.
- ccache/sccache wired for every generator family where `CMAKE_CXX_COMPILER_LAUNCHER` actually works (Makefiles, Ninja, Ninja Multi-Config), plus new generator shorthands (`"ninja-multi"`, `"make"`, `"xcode"`) alongside `"ninja"`/`"vs"`.
- The Conan adapter derives its build type from the active preset or `project.optimize`, instead of always installing Release dependencies.
- A public dependency-registry registration API (`cmakeless.register_dependency(...)`) and installed-plugin discovery via the `"cmakeless.registry"` entry-point group; the curated list itself stays ten packages for now (Phase 5.3 grew it).
- Private include directories (`target.include_dirs(...)`) and a per-target C++ standard override (`target.cpp_std`), closing two of the four target-vocabulary gaps.
- The Python floor drops to 3.12 (not 3.10, to keep the PEP 695 syntax already in `api/targets.py` and `_parallel.py` unrewritten); CI tests 3.12 and 3.13 across all three OSes.

**Exit criterion:** every dependency/generator/target-vocabulary gap above is closed, with zero behavior change for a project that does not opt into the new surface.

## Phase 5.1: The Language Unlock, v0.5.1

The `When` condition object and everything it powers, the highest-leverage addition in this release, because it turns `raw_cmake()` from a necessity into a rarity while staying a closed, validated vocabulary rather than a new DSL:

- `When.platform(...)`, `When.compiler(...)`, `When.config(...)`, `When.option(...)`, composable with `&`/`|`/`~`; wired into `define()`, `compile_options()`, and the new `link_options()` (mirroring `compile_options()`). The legacy `when="gcc|clang"` string form stays as sugar for `When.compiler(...)`.
- Precompiled headers and unity builds (`target.pch = [...]`, `target.unity = True`), retiring the `raw_cmake()` workaround its own docstring used to demonstrate.
- `project.option(name, default=..., help=..., type=...)`, validated at freeze time, listed by the new `cmakeless options` verb, and usable in `When.option(...)`.
- `Preset(options={...}, env={...}, inherits="base")`, so a preset can set cache variables, an environment block, and inherit from another preset, validated the same way toolchain references already are.

**Exit criterion:** a mixed-standard, mixed-configuration project (a vendored C++17 core, a C++23 app, a Debug-only sanitizer flag, an optional GUI target gated on a cache variable) is describable without `raw_cmake()`.

**Deferred from this phase:** a structural `if()`-block renderer for `When` so `link()`/`add_subproject()` can accept `when=` directly (only the compile-level generator-expression form shipped in 5.1). Blocked on new `LinkModel`/`SubprojectModel` fields and on resolving how `When.config(...)` behaves under multi-config generators, where `CMAKE_BUILD_TYPE` is not set at configure time (Visual Studio, Xcode, Ninja Multi-Config); Phase 9 shipped `link(when=)`, `depends(when=)`, and `add_subproject(when=)`; a build-configuration test on a subproject is refused for exactly that reason.

## Phase 5.2: Custom Build Steps, v0.5.2

- `project.add_command(output=[...], command=[...], depends=[...], comment=...)`, returning a handle usable in a target's `add_sources()` and in another command's or custom target's `depends=`.
- `project.add_custom_target(name, command=[...], depends=[...])` for always-run targets (asset cooking, lint, docs).
- Commands are argument lists, never shell strings: portable across cmd/POSIX by construction, and injection-proof (CMake's `VERBATIM` keyword is always emitted). An output nothing consumes is a freeze-time warning, not a build error.

**Exit criterion:** a code-generation step (a version-info source file) and an asset-cooking step are both describable without `raw_cmake()`, and the generated `add_custom_command`/`add_custom_target` blocks are indistinguishable from hand-written modern CMake.

## Phase 5.3: The Interop Unlock, v0.5.3

Carried over from the "call `include()` and read variables from Python" idea: the last gap the escape hatch never covered, reflecting what a `.cmake` file or built-in module actually defines through real CMake instead of guessing at it:

- `project.include("cmake/print_build_summary.cmake")` / `project.include_module("CheckCXXCompilerFlag")` with reflection: run real CMake (script mode, falling back to a throwaway configure for the commands script mode rejects, plus the File API for a best-effort read of any targets declared) to discover a module's functions, variables, and targets, and validate `mod.call(...)`/`mod.variable(...)` invocations before emission, never a hand-written CMake-language parser.
- `project.cmake_info()`: a post-configure read of the resolved generator, compiler ID/version, system name/processor, and the project's own options' final values, via the same File API pattern `targets_info()` already uses.
- The curated dependency registry grew from ten packages to over forty, spanning general-purpose, gaming, and finance/engineering staples (the registration mechanism from Phase 5.0 was always the seed, not the ceiling).

**Exit criterion:** a project reflects a local `.cmake` helper and a built-in CMake module, calls a function and reads a variable each discovered, and reads the resolved generator, compiler, and system after configure, all without a hand-written CMake-language parser anywhere in CMakeless.

**Deferred from this phase:** target discovery for `include()`/`include_module()` is best-effort (an include that only works inside its real parent project reports no targets rather than failing the call), and `mod.variable(...)` reads one discovered variable's value at a time rather than bulk-exporting every variable an include defines.

## Phase 5.4: The Portability Release, v0.5.4

The industries-readiness work (gaming, finance, engineering, aerospace):

- A curated toolchain gallery: `Toolchain.arm_none_eabi()`, `Toolchain.emscripten()`, `Toolchain.android(ndk=..., abi=...)`, `Toolchain.ios()`, each validated with the project's signature helpful errors.
- `cmakeless sbom` (CycloneDX/SPDX from `cmakeless.lock`'s already-complete dependency inventory), `--offline` (fail loudly rather than fetch) plus a mirror map, and a `cmakeless vendor` verb to download every locked dependency for zero-network builds.
- `project.lint(clang_tidy=True, iwyu=False)` (and a per-target `target.lint(...)` override) wiring `CXX_CLANG_TIDY`/`CXX_INCLUDE_WHAT_YOU_USE` per target.
- A `cmakeless doctor` verb: one command that checks CMake version, generator, compilers, ccache, vcpkg/Conan, and network access, and prints exactly what a new machine is missing.

**Exit criterion:** a project registers a bare-metal ARM toolchain and an iOS toolchain without installing either SDK, generates a CycloneDX and an SPDX bill of materials from `cmakeless.lock`, vendors its one dependency and rebuilds with `--offline` using only the local copy, wires `clang-tidy` into its default build, and `cmakeless doctor` reports the local machine's CMake/generator/cache/network status with no project present at all.

**Deferred from this phase:** full `--offline` support for the vcpkg and Conan backends is real but partial, vcpkg is checked against its own `vcpkg_installed` output directory (no fetch is attempted if that manifest is already satisfied) and Conan is asked for `--build=never` instead of `--build=missing`, but neither backend's own network access is intercepted by CMakeless directly, since both fetch through external tooling outside CMakeless's Python (vcpkg's toolchain-triggered install runs inside CMake's own configure step; Conan's install step is a real subprocess CMakeless only supervises).

## Phase 5.5: Documentation and Quality Debt, v0.5.5 (beta)

The adoption-friction work a growing user base starts to feel, closed out before v1.0's stability promise:

- **`project.cmake_globals(toolchain=...)`**: a `CMakeGlobals` object exposing every CMake variable a real (throwaway) configure defined, as attributes, so `if hasattr(cmake, "ANDROID"): app.link(...)` can check the compiler, the architecture, or anything else CMake itself knows, before a single line of `CMakeLists.txt` is emitted. `hasattr(...)` mirrors CMake's `if(DEFINED ...)`, not `if(...)`: a platform variable like `ANDROID`/`IOS`/`WIN32` is only ever set, never defined-and-false. Since a bare `Project` has no single "active toolchain" outside of what presets reference, an explicit `toolchain=` argument answers the question under a specific cross-compilation target; the default reflects the host build.
- A ten-minute [tutorial](tutorial.md) and a task-oriented [cookbook](cookbook.md) ("add an include dir", "cross-compile for ARM", "use a private dependency mirror", and more).
- A [migration guide](migration.md) from raw CMake: an idiom mapping table, a worked conversion example, and an honest list of what still needs `raw_cmake_file()`.
- An error-message golden-file test suite (`tests/unittests/errors/`), covering one representative case per error class, so a regression in diagnostic quality fails CI the same way a regression in emitted CMake already does.
- A refreshed, real benchmark table and a `benchmarks.yml` GitHub Actions workflow (`workflow_dispatch`) to source Linux/macOS/free-threaded numbers going forward.

**Exit criterion:** a project queries `project.cmake_globals()` to branch on the host platform and, separately, under an explicit cross-compilation toolchain; a newcomer can go from `pip install` to a tested, linked, dependency-using project using only the tutorial; the cookbook and migration guide are real, runnable documents, not stubs; and an error-message regression fails the test suite the same way an emitted-CMake regression does.

**Deferred from this phase:** the benchmark table's Linux, macOS, and free-threaded (`3.14t`) rows remain `_to fill_`, sourced by triggering the new `benchmarks.yml` workflow by hand; only the Windows/CPython 3.13 row was re-measured directly during this phase.

## Phase 5.6: v1.0, the Stability Promise, v1.0.0 (Production/Stable)

v1.0 is a social contract, not a feature list. Declaring it required:

- **C++20 modules**: `add_library(..., modules=[...])` and `add_module_sources(...)` emit `target_sources(... FILE_SET CXX_MODULES ...)`, `PUBLIC` for a library so consumers can import it, `PRIVATE` otherwise. The CMake floor rises to 3.28 only for a project that actually declares modules; every other project's generated file is byte-identical to before. Freeze-time checks cover the C++20 minimum, source/module double-declaration, and header-only libraries; `cmakeless doctor` reports whether the local CMake and generator qualify.
- **Public API frozen and audited**: the surface is snapshotted, inherited methods and full signatures included, by `tests/unittests/test_public_api.py`, so drift fails CI instead of review. Each layer package now genuinely re-exports its submodules' public names, enforced by `tests/unittests/test_package_exports.py`. Nothing was deprecated during 0.x, so there was nothing to delete; what was missing was the mechanism, now `cmakeless._deprecation`.
- **Documentation complete**: tutorial, cookbook, migration guide, API reference, and a new [STABILITY](stability.md) page stating exactly what the version number covers.
- **Real-world validation, made mechanical**: `tests/integration/` builds every project under `examples/` from its real `cmakelessfile.py`, so a change that breaks documented usage fails before anyone else meets it. It found two real bugs on its first run.
- **SemVer with teeth**: breaking changes mean 2.0, and migration paths are mandatory (a `DeprecationWarning` naming the new spelling, one minor version of overlap minimum).

Two supporting changes landed with it: the license moved from MPL-2.0 to Apache-2.0, and the CLI moved from `argparse` to [Typer](https://typer.tiangolo.com/), which makes Typer CMakeless's one runtime dependency, confined to `cli.py` so that importing `cmakeless` in a build description still pulls in nothing but the standard library.

**Deferred from this phase:** installing and exporting C++20 module interfaces was refused at freeze time; Phase 12 lifted that once CMake's documentation showed it was no longer experimental. `import std` is still deferred: in CMake 4.4 it remains behind the `CMAKE_EXPERIMENTAL_CXX_IMPORT_STD` gate, whose UUID upstream rotates every release.

## Phases 6 to 12: the industry release, v1.1.0

Seven phases, planned in IMPROVEMENTS.md and SUGGESTIONS.md, shipped together
in 1.1.0. Each kept the rule that it ends with something a real user can
run; the exit criteria below are covered by unit tests, the
`tests/integration/` example builds, or both.

### Phase 6: Every language, every linker

- Language inference from source suffixes (C, ASM, ASM_MASM, CUDA, HIP, ISPC, Fortran, OBJC, OBJCXX), `c_std`, and an unknown-suffix notice.
- Typed links: `System.threads()`, `System.library()`, `System.framework()`, `Imported()`, and `when=` on `link()`/`depends()`.
- Frontend-aware flags: warning and sanitizer syntax keyed on `CMAKE_CXX_COMPILER_FRONTEND_VARIANT`, so clang-cl gets `/W4`, never `-Weverything`; linker flags through `LINKER:` per linker family.
- CMake 4 compatibility for fetched dependencies, `SYSTEM` dependencies, scheme checks on every URL, and a CI matrix over CMake 3.25, 3.28, and latest with GCC, Clang, and clang-cl.

**Exit criterion:** a mixed C and C++ project linking `Threads::Threads` builds under `warnings="max"` with warnings as errors, with both Clang and clang-cl (example 14).

### Phase 7: Ship it

- `object` and `plugin` libraries, ABI `version`/`soversion`, `output_name`, `visibility`, `gui`, `msvc_runtime`, linker scripts, map files, and `post_build()`.
- `install()` components, relative RPATH, runtime-dependency bundling, Python-module installs, and `install_files()`; CPack metadata and six more formats.
- CTest properties (timeout, labels, environment, fixtures, serial, will-fail) and `cmakeless test --filter/--label/--repeat/--junit`.
- `--target`, `--jobs`, `--config`, `--verbose`, `--fresh`, `-D`; `Cpu` targeting; `init --template` with six templates.

**Exit criterion:** an ABI-versioned shared library installs into a layout that runs on a clean machine, and packages with vendor, description, and license (example 16).

### Phase 8: Evidence

- Pin provenance in `cmakeless.lock`, `supply_chain="strict"`, `allow_system()`, `cmakeless audit` with `--approve`, and `lock --package`.
- Reproducible bills of materials; streamed, retried downloads.
- `Profile.hardened()`, `.reproducible()`, `.low_latency()`, `.embedded()`, `.safety_critical()`.
- `cmakeless evidence` (manifest, toolchain, SBOM, SLSA provenance, hashes, JUnit) and `cmakeless verify`.

**Exit criterion:** two SBOM runs over one lockfile are byte-identical, strict mode refuses a trust-on-first-use pin, and the evidence bundle is written for a built project.

### Phase 9: A way in

- `cmakeless import` reads an existing project's File API codemodel and writes `cmakelessfile.py`; `--check` configures both and compares them.
- `use_qt()`, `cmakeless explain`, `cmakeless diff --exit-code`, structural `When` for subprojects, and diagnostics naming the declaring line.

**Exit criterion:** a real two-target CMake project imports and `--check` reports no difference.

### Phase 10: Quality verbs

- `cmakeless coverage`, `add_fuzz_target()` with `cmakeless fuzz`, `cmakeless pgo`, compliance rule sets, `lint(cppcheck=)`, `cmakeless lint --report sarif`, shader and asset pipelines, and `DependencyResolved`/`TestFinished`/`JsonObserver` with `--json`.

**Exit criterion:** a labeled test, a fuzz target outside the default build, and an asset-cooking step build together (example 18).

### Phase 11: Scale

- The emitter split into `flags`, `target_settings`, `install_emitter`, `tests_emitter`, `instrumentation`, and `quoting` modules; per-target settings in one `TargetPropertiesModel`; new checks in `validate_settings`.
- Plugin extensions (`cmakeless.extensions`, `register_extension()`, `target.extend()`) and template plugins (`cmakeless.templates`).
- Workspaces with one shared lockfile, `--project`, and `--affected-since`; `Cache.ccache()`/`Cache.sccache()`; `cmakeless profile`.

**Exit criterion:** a two-member workspace builds against one lockfile (example 17).

### Phase 12: Ecosystem formats

- Installing and exporting C++20 module interfaces; CPS export (floor 4.3 per project) and pkg-config files; `sign()`; `cmakeless matrix`.

**Exit criterion:** a module library emits its `FILE_SET CXX_MODULES` install and `CXX_MODULES_DIRECTORY` export, and a CPS export raises only its own project's floor.

**Deferred, honestly:** `import std` (still experimental upstream, see Phase 5.6); a VS Code extension (the `--json` event stream and `cmakeless explain` are the protocol it will build on); macOS notarization (`codesign` signing ships, `notarytool` submission needs Apple credentials a build tool should not hold); OSV vulnerability lookups in `cmakeless audit` (C++ packages have no consistent ecosystem identifier there yet, so `audit` reports provenance and curated versions instead); and whole-target `when=` gating, which would need every consumer to carry the same condition.

## Phase 13: Testable descriptions and Conan recipes, v1.2.0

Two requests from users shaped this phase: build scripts are almost never
tested (a comment from a C++ developer reviewing cmakeless), and Conan users
want `conanfile.py` to be their only project file (issue #45).

- `load_project()`, `ProjectView`, and `TargetView` load a description without building and expose its targets, links, defines, and per-target CMake for assertions.
- `assert_cmake_snapshot()` and the `cmake_snapshot` pytest fixture (registered through the `pytest11` entry point) record the generated CMake for review; `--update-cmake-snapshots` records it.
- Every `init` template ships `tests/test_build_description.py`, run by its CI.
- `project.dependencies.provide()`, bare-name `depends("fmt")` for provided packages, and the `"provided"` package manager: `find_package()` only, no lockfile.
- `project_from_conanfile(self)` builds a project from a Conan recipe's graph inside `generate()`, without importing Conan.
- The FAQ records why the build is described in Python and not C++, and why Python then CMake then Ninja is not overkill.

**Exit criterion:** a Conan recipe with `requires = "fmt/11.2.0"` builds through `conan build .` with cmakeless writing its `CMakeLists.txt` and no lockfile (example 19), and a project's own pytest suite checks its targets and a recorded CMake snapshot without CMake or a compiler (example 20).

## Phase 14: One toolchain, v1.3.0

Until now CMakeless mostly answered "how do I stop writing CMake?". This phase
answers the larger question behind it: "why does every C++ team assemble its
own toolchain?". The tools that make C++ safe already exist; what was missing
was one place that sets them up and runs them.

- `Quality`, one switch per check, and `cmakeless check`, one gate for a desk, a git hook, and CI. A check that cannot run is reported as skipped, and `--strict` fails on it.
- `cmakeless format`, `cmakeless docs`, and `cmakeless perf` with no `.clang-format`, `Doxyfile`, or profiler command line to write. `cmakeless lint` gains cppcheck, `--fix`, and parallel runs.
- `cmakeless doctor` lists every tool, what it unlocks, and how to install it on this machine. The `cmakeless[tools]` extra installs the ones that ship as Python packages.
- `cmakeless hook` installs a pre-commit check, and `cmakeless skill` teaches coding assistants to use CMakeless.
- Sanitizers and fuzzing made to work in practice: undefined behavior now fails a test instead of only printing, fuzzing instruments the libraries under test, and Clang's sanitizers start on Windows.

**Exit criterion:** every `cmakeless init` template passes `cmakeless check --strict` in CI with GCC and Clang, with nothing skipped, and a project with no config files catches a use-after-move, a heap overflow, and a signed overflow (example 21).

**Deferred, honestly:** a benchmark verb with baselines (`cmakeless bench`), a file watcher that rechecks on save, and reading IWYU's advice into the gate.

## Beyond 1.0 (unscheduled, honestly)

Ideas we are deliberately _not_ promising dates for: a public emitter API for alternative outputs, remote build execution, and the deferred items above. The importer and workspaces, once listed here, shipped in 1.1.0.

## Non-Goals, Permanently

Repeated here because roadmaps grow by accretion and this one must not:

- **Not a reimplementation of the tools we drive.** No compilation scheduling, no formatter, no analyzer of our own. CMake, Ninja, LLVM, cppcheck, and Doxygen own those; our job is to set them up and run them well.
- **Not a silent installer.** `cmakeless doctor` names the command that installs a tool. Running it is the user's decision.
- **Not a new language.** `cmakelessfile.py` is plain Python. Any proposal that adds CMakeless-only semantics to Python syntax is rejected on arrival.
- **Not a package repository.** We adapt to vcpkg/Conan/upstream sources; we never host packages.

Want to bend the timeline? The fastest way is to grab a phase item: see [CONTRIBUTING](https://github.com/bbalouki/cmakeless/blob/main/CONTRIBUTING.md).
