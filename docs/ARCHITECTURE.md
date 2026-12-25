# CMakeless Architecture

This document describes how CMakeless is designed, how the codebase is organized, and why each decision was made. If [INTRODUCTION](INTRODUCTION.md) is the "why", this is the "how".

## Design Goals

Every architectural decision below serves four goals, in priority order:

1. **A tiny, obvious public API.** The end user sees a handful of classes. Everything else is private machinery.
2. **Fail early, fail in Python.** Every error that can be caught before CMake runs must be caught before CMake runs, and reported as a normal Python exception with a helpful message.
3. **Readable output.** The generated `CMakeLists.txt` must look like an expert wrote it by hand: modern, target-centric, deterministic, diffable. Users must be able to walk away from CMakeless at any time and keep their build.
4. **Delegate, never reimplement.** CMake builds, clang-tidy analyzes, Doxygen documents. CMakeless is the one place that sets each of them up, runs them, and reports what they found.

## The Big Picture: Four Layers

CMakeless is a strict layered architecture. Each layer depends only on the layer directly below it. Data flows down; results and errors flow back up.

```mermaid
flowchart TD
    A["<b>1. API layer</b><br/><code>cmakeless/api/</code><br/>What the user touches: Project, Executable, Library, Dependency, Toolchain, Preset.<br/>Friendly, forgiving, mutable while the user is describing the build."]
    B["<b>2. Model layer</b><br/><code>cmakeless/model/</code><br/>The single source of truth: an immutable, validated build graph made of frozen dataclasses.<br/>No CMake knowledge, no subprocess calls, pure data."]
    C["<b>3. Emitter layer</b><br/><code>cmakeless/emitter/</code><br/>Walks the model and generates idiomatic, modern CMakeLists.txt, preset files, and toolchain files.<br/>Deterministic: same model in, same bytes out."]
    D["<b>4. Driver layer</b><br/><code>cmakeless/driver/</code><br/>Runs cmake / ctest / cpack as subprocesses, consumes the CMake File API for structured results,<br/>and translates CMake failures into Python exceptions."]

    A -->|"freeze() + validate"| B
    B -->|"visit"| C
    C -->|"invoke"| D
```

Each arrow is also a one-way door: nothing below a layer imports from above it, so `cmakeless.model` never imports `cmakeless.api`, and `cmakeless.emitter` never imports `cmakeless.driver`. That constraint is enforced by the package layout, not just convention (see [Repository Layout](#repository-layout)).

### Why layers, and why these layers

The separation between **API** and **model** exists because the two have opposite needs. While the user is describing a build, objects must be mutable and forgiving (`app.link(engine)` after construction). Once description ends, everything downstream wants immutability: the emitter can cache, the validator can reason about the whole graph at once, and parallel threads can share the model without locks. `Project.build()` is the boundary: it freezes the API objects into the model, validates, and only then proceeds.

The separation between **model** and **emitter** is what keeps us honest about goal 4. The model knows nothing about CMake syntax. This means the emitter is replaceable and testable in isolation (feed it a model, assert on the generated text), and it leaves the door open for other emitters later (for example, a compile_commands-only emitter for tooling) without touching the user-facing API.

The separation between **emitter** and **driver** means generation never requires CMake to be installed. You can generate, inspect, and commit build files on a machine that has never seen a compiler. Only `build()`, `configure()`, and `test()` need the real tool.

### What happens inside `project.build()`

The four layers are not just a static picture: every call to `project.build()` walks down through all of them and back up, in this order.

```mermaid
sequenceDiagram
    participant U as cmakelessfile.py
    participant P as Project (API layer)
    participant M as Model layer
    participant E as Emitter layer
    participant D as Driver layer
    participant C as cmake (subprocess)

    U->>P: project.build()
    P->>M: freeze() + validate()
    alt invalid build description
        M-->>P: ConfigurationError
        P-->>U: raised, with the offending line
    else valid
        M-->>P: immutable build graph
        P->>E: emit(graph)
        E-->>P: CMakeLists.txt / CMakePresets.json / toolchain files
        P->>D: configure() then build()
        D->>C: cmake -S . -B build/... (and the matching build command)
        C-->>D: exit code + CMake File API replies
        alt cmake or compiler failed
            D-->>P: CMakeError (parsed stderr, command line, log path)
            P-->>U: raised
        else success
            D-->>P: TargetInfo / BuildEvent stream
            P-->>U: control returns, binaries exist
        end
    end
```

`configure()` and `test()` follow the same shape, entering at the driver step that matches the verb. This is also why generation (freeze through emit) never needs CMake on `PATH`: the driver is the only layer that shells out.

## The Public API

The user-facing surface is intentionally small, and the intent is that the classes you actually construct in a `cmakelessfile.py` stay close to this size forever:

| Class                         | Role                                                                                                            |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `Project`                     | The root object and facade. Owns targets, settings, and the `build()`/`configure()`/`test()`/`install()` verbs. |
| `Executable`                  | A runnable target. Created via `project.add_executable(...)`.                                                   |
| `Library`                     | A static, shared, or header-only library. Created via `project.add_library(...)`.                               |
| `Test`                        | A test executable registered with CTest. Created via `project.add_test(...)`.                                   |
| `PythonModule`                | A pybind11/nanobind extension module. Created via `project.add_python_module(...)`.                             |
| `Dependency`                  | An external package requirement, usually created implicitly by `target.depends("fmt/10.2.1")`.                  |
| `Toolchain`                   | A compiler/platform description for cross or pinned builds.                                                     |
| `Preset`                      | A named bundle of configuration (build type, flags, toolchain) mapped onto CMake presets.                       |
| `Option`                      | A typed CMake cache variable. Created via `project.option(...)`.                                                |
| `When`                        | A composable build-time condition (`&`/`\|`/`~`), for `define()`, `compile_options()`, and friends.             |
| `Command` / `CustomTarget`    | A custom build step or always-run target. Created via `project.add_command(...)`/`add_custom_target(...)`.      |
| `CMakeModule`                 | A reflected `include()`/`include_module()`, with validated `.call()`/`.variable()` access.                      |
| `CMakeGlobals`                | Every CMake variable a real configure defined, as attributes. Created via `project.cmake_globals()`.            |
| `System` / `Imported`         | Typed link targets: the thread library, OS libraries, Apple frameworks, imported targets.                       |
| `Profile` / `Cpu`             | Composable industry profiles and typed CPU targeting, on the project or per target.                             |
| `Rules` / `Signing` / `Cache` | Compliance-oriented clang-tidy rule sets, install-time signing, shared compiler caches.                         |
| `Workspace`                   | Several projects in one repository, built against one shared lockfile.                                          |
| `ProjectView` / `TargetView`  | Read-only views for testing a description. Created via `load_project(...)`, never by building.                  |

Alongside these builders, the public surface also re-exports read-only result types (`CMakeInfo`, `CompilerInfo`, `TargetInfo`, `RegistryEntry`), the `Observer` event types (`StepStarted`, `StepFinished`, `StepFailed`, `BuildEvent`), the error hierarchy (see below), the version floors and conventions the emitter works to (`CMAKE_MINIMUM_VERSION`, `CXX_MODULES_MINIMUM_VERSION`, `MIN_PYTHON_VERSION`, `BUILD_SCRIPT_NAME`), the free-threading helpers (`gil_enabled`, `parallel_map`), and the deprecation helpers (`deprecated`, `warn_deprecated_argument`): data, diagnostics, and utilities you read or call, not classes you construct. Several of those are defined in underscore-prefixed modules, which is exactly why they are re-exported here: a user must never reach a public name through a submodule, and a test enforces that every public name in a private module appears in `__all__`. `cmakeless.__all__` is the authoritative, current list, and since 1.0 it is frozen: `tests/unittests/test_public_api.py` snapshots every exported name, its inherited methods, and their full signatures against a golden file, so drift fails CI rather than review. What that promise does and does not cover is spelled out in [STABILITY](stability.md).

Users never import from `cmakeless.model`, `cmakeless.emitter`, or `cmakeless.driver`. Those are implementation details, and the package layout enforces it: only names re-exported in `cmakeless/__init__.py` are public, and the package ships `py.typed` so every signature is checked by the user's IDE and type checker.

A deliberate non-feature: there is no CMakeless DSL, no YAML dialect, no magic globals. A `cmakelessfile.py` is a plain Python script that happens to import `cmakeless`. Anything Python can do (conditionals, loops, functions, reading environment variables, importing your own helper modules), your build description can do, with zero new semantics to learn.

## Entry Points: `cmakelessfile.py` and the CLI

The user's build description lives in **`cmakelessfile.py`** at the project root. This is a convention, not a requirement, chosen deliberately over a single-module design ("just one `cmakeless.py` file") for three reasons:

1. `cmakelessfile.py` names the user's _intent_ (this file builds the project), the way `conanfile.py` and `noxfile.py` do, while `cmakeless.py` would name our library and shadow the actual `cmakeless` package on the import path, a classic Python footgun.
2. The library itself must be a package, not a module, because the four layers above need separate, privately importable subpackages to grow without breaking users.
3. A predictable filename lets the CLI find the build description with zero configuration.

Both invocation styles are first-class:

```bash
$ python cmakelessfile.py   # the script is the tool
$ cmakeless build           # the CLI finds cmakelessfile.py and runs it
$ cmakeless configure --preset debug
$ cmakeless test
$ cmakeless clean
$ cmakeless init            # scaffold a new project interactively
$ cmakeless doctor          # report what this machine is missing
$ cmakeless --install-completion   # tab completion for your shell
```

The `cmakeless` console script and `python -m cmakeless` share one implementation in `cmakeless/cli.py`.

## Repository Layout

Standard src-layout, so the installed package is what gets tested, not the working directory:

```text
cmakeless/
├── pyproject.toml            # PEP 621 metadata; one runtime dependency (Typer)
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── src/
│   └── cmakeless/
│       ├── __init__.py       # the ONLY public import surface
│       ├── py.typed
│       ├── cli.py            # Typer entry point and the core verbs
│       ├── _cli/             # shared CLI options and the workflow verbs
│       ├── errors.py         # exception hierarchy (see below)
│       ├── _deprecation.py   # one spelling for retiring public API
│       ├── api/              # layer 1: Project, targets, profiles, workflows, workspaces
│       ├── model/            # layer 2: frozen dataclasses, languages, validation
│       ├── emitter/          # layer 3: model -> CMake (flags, targets, install, tests)
│       ├── driver/           # layer 4: subprocess, File API, tool catalogue, checkers, SARIF
│       ├── deps/             # dependency-provider strategies, downloads, SBOMs
│       └── tools/            # above the layers: importer, templates, git hook, skill installer
│       └── skills/           # the agent skill that ships in the package
├── tests/
│   ├── unittests/            # mirrors src/ structure; pytest
│   └── integration/          # builds every examples/ project for real
├── examples/                 # runnable example projects, smallest first
└── docs/
    ├── index.md              # documentation site entry point
    ├── INTRODUCTION.md       # the why: problem, idea, and why Python
    ├── ARCHITECTURE.md       # this file
    ├── FEATURES.md           # the before/after feature catalog
    ├── ROADMAP.md            # phase-by-phase plan
    ├── toolchain.md          # every check and verb, and what to install
    ├── tutorial.md           # a ten-minute, linear first project
    ├── cookbook.md           # task-oriented recipes
    ├── migration.md          # introducing CMakeless into raw CMake
    ├── stability.md          # what 1.0 promises, and how it is enforced
    └── benchmarks.md         # measured parallelism wins
```

`pyproject.toml` declares **exactly one runtime dependency**, [Typer](https://typer.tiangolo.com/), and it is confined to `cli.py`. A tool whose reason to exist is reducing build friction must not bring a dependency tree, so the rule is drawn at the layer boundary rather than at zero: the four layers are standard library only (`dataclasses` for the model, `subprocess` for the driver, `json` for the File API), and nothing below `cli.py` imports Typer. A `cmakelessfile.py` that does `from cmakeless import Project` therefore pulls in no third-party code at all, and `import cmakeless` keeps working even if the CLI's dependency is absent.

Typer earns the exception because the CLI is a real user interface, not an afterthought: declarative commands typed with `Annotated`, per-verb help generated from the same docstrings mypy checks, and shell completion that argparse would have required hundreds of hand-written lines to match. The cost is bounded and reviewable, and the benefit lands on the surface users touch first.

## Design Patterns, Named

CMakeless uses classic, [design patterns](https://github.com/bbalouki/DesignPatterns) deliberately, so that any contributor can locate responsibility by name:

- **Facade.** `Project` is a facade over the entire pipeline. `project.build()` hides freeze, validate, emit, configure, and compile behind one verb. The library as a whole is a facade over CMake.
- **Builder.** The API layer is a builder for the model layer: users incrementally describe (`add_library`, `link`, `depends`), then `freeze()` produces the immutable product.
- **Visitor.** The emitter is a visitor over the build graph. Each node type (executable, library, test, install rule) has a visit method that contributes its section of the generated file. New node types plug in without modifying the traversal.
- **Strategy.** Anything with interchangeable backends is a strategy behind a small interface: CMake generators (Ninja, Visual Studio, Xcode), and above all **dependency providers**.
- **Adapter.** Each dependency provider in `cmakeless/deps/` (FetchContent, `find_package`, vcpkg, Conan) adapts a foreign tool to the single internal `DependencyProvider` interface, so `target.depends("fmt/10.2.1")` never changes when the backend does. The `"provided"` strategy is the degenerate case: a tool driving cmakeless (a Conan recipe calling `project_from_conanfile()`) already installed every package, so it fills metadata, emits `find_package()`, and records no lock.
- **Composite.** A `Project` may contain subprojects; targets and subprojects form a tree that the emitter and validator traverse uniformly.
- **Template Method.** Target emission shares a fixed skeleton (declare, inputs, properties, links, install) with per-target-type overrides, which is what keeps the generated CMake uniform and boring. The "inputs" step is why C++20 module interfaces cost one new block rather than a new traversal: every target kind asks for its sources and its module file set the same way, and only the visibility differs.
- **Observer.** The driver publishes progress events (configure started, target compiled, test finished) to subscribers, so the CLI progress display, IDE integrations, and CI log formatting are listeners, not special cases inside the driver.

## How 1.1 Kept the Layers Small

The 1.1 release added a great deal of vocabulary without growing the files
that already held the most logic:

- **One properties node per target.** Output, ABI, platform, and tooling
  settings live in `TargetPropertiesModel` (in `model/properties.py`), so the
  four target models gained one field instead of a dozen each. New checks
  live in `model/validate_settings.py`.
- **Emission by concern.** `emitter/flags.py` owns compiler syntax and
  linker families (the single place clang-cl is told apart from GCC),
  `emitter/target_settings.py` owns per-target properties,
  `emitter/install_emitter.py` owns install, export, CPack, and signing,
  `emitter/tests_emitter.py` owns CTest registration, and
  `emitter/instrumentation.py` owns coverage, PGO, and time traces. The
  visitor only decides where each section lands.
- **Workflows beside the facade.** `api/workflows.py`, `api/_quality.py`, and
  `api/_evidence.py` hold the verbs beyond configure, build, and test, all
  driving the same `Project` pipeline.
- **Tools above the layers.** `cmakeless.tools` (the importer and templates)
  may use every layer, and no layer imports it.
- **Plugins at the edges.** Registry entries, toolchains, templates, and
  target extensions load from entry points; extension output is fenced in the
  generated file with the plugin's name and version.

## How the Toolchain Fits the Layers

The checks added in 1.3 follow the same division as the build:

- **One catalogue.** `driver/toolbox.py` lists every external tool with its
  executables, what it unlocks, and its install command per platform.
  `cmakeless doctor`, the checks, and every "is not on PATH" error read from
  it, so a new tool is described once.
- **One adapter per tool.** `driver/checkers.py`, `driver/doxygen.py`, and
  `driver/profilers.py` build the command lines and turn output into `Finding`
  objects. They share one rule: a tool that fails without reporting anything is
  an error, never a clean result.
- **The policy is data.** `api/quality.py` holds `Quality`, a frozen dataclass.
  It is not part of the model, because it changes how a project is checked and
  never what CMake is generated.
- **One gate.** `api/_checks.py` holds a table of checks, each with a name, the
  switch that enables it, the tool it needs, and a function. Adding a check is
  adding a row.

## Error Handling: Errors Are a Feature

The single biggest quality-of-life difference over raw CMake is _when_ and _how_ things fail. The rules:

1. **Validate at freeze time.** Unknown source files, dependency cycles, linking a test-only target into a release binary, a typo in a C++ standard: all reported before CMake is ever invoked, with the offending `cmakelessfile.py` line in the traceback.
2. **Translate at run time.** When CMake or the compiler does fail, the driver parses the output and raises a structured exception instead of dumping a wall of text.
3. **One hierarchy.** Everything raised on purpose derives from `CmakelessError`:

```mermaid
flowchart TD
    Base["CmakelessError"]
    Config["ConfigurationError<br/>invalid build description<br/><i>caught at freeze</i>"]
    Dep["DependencyError<br/>package cannot be resolved or fetched"]
    Tool["ToolchainError<br/>compiler/toolchain missing or misconfigured"]
    CMake["CMakeError<br/>CMake itself failed; carries parsed stderr,<br/>the exact command line, and the log path"]

    Base --> Config
    Base --> Dep
    Base --> Tool
    Base --> CMake
```

Every message must say three things: what went wrong, where (file and target), and what to try next. A message that fails the "what to try next" test is a bug.

## Free-Threaded Python: Parallelism Where It Pays

CMakeless targets Python 3.12+ (CI also runs 3.13, 3.14, and the free-threaded 3.14t) and is designed for the free-threaded interpreter (PEP 703, supported non-experimentally since 3.14). The immutable model layer is what makes this safe and cheap: frozen dataclasses can be shared across threads with no locks and no copies.

Parallelism is applied only where wall-clock time actually lives:

- **Dependency resolution.** Fetching and resolving N external packages is embarrassingly parallel network and disk I/O; each provider strategy runs in its own thread.
- **Multi-configuration emission.** Emitting Debug/Release/RelWithDebInfo trees, or several presets, are independent pure functions over the same frozen model.
- **Orchestration.** Driving multiple CMake configurations or test partitions concurrently, with the Observer events merged into one coherent progress stream.

On a standard GIL build everything still works; the executor degrades to interleaved I/O concurrency, which is where most of the benefit is anyway. Detection is a single startup check (`sys._is_gil_enabled()`), never a fork in the codebase.

The compile itself is _not_ our parallelism: that belongs to Ninja and the compiler, and per goal 4 we delegate it.

## What the Emitter Must Guarantee

Because the generated `CMakeLists.txt` is our public face to the rest of the ecosystem, it has its own contract:

- **Modern, target-centric CMake only.** `target_include_directories`, `target_compile_features`, `target_link_libraries` with explicit visibility. Never directory-level globals, never `include_directories()`, never `file(GLOB)` at configure time (globs are expanded by CMakeless in Python, where they can be validated).
- **Deterministic.** Same model in, byte-identical output out. Sorted where order is arbitrary. This makes output committable and diffs reviewable.
- **Self-describing.** A generated header comment states the CMakeless version and the source `cmakelessfile.py`, so a reader landing in the file knows where the truth lives.
- **Standalone.** The output must build with plain `cmake` on a machine without Python. This is the no-lock-in promise made mechanical.

## Read Next

- [FEATURES](FEATURES.md): The complete feature surface built on this architecture.
- [ROADMAP](ROADMAP.md): The order in which these layers get built.
- [CONTRIBUTING](https://github.com/bbalouki/cmakeless/blob/main/CONTRIBUTING.md): How to help build them.
