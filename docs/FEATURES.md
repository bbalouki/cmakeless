# CMakeless Features

Everything CMakeless does for you, organized by one rule: **you write the intent, we run the tools.** For each feature you see the Python you write and the CMake ritual you no longer perform. All examples use the same project as [INTRODUCTION](INTRODUCTION.md): a game called `mygame` with an `engine` library.

The design principles behind this surface are in [ARCHITECTURE](ARCHITECTURE.md).

---

## 1. Projects and Targets

### Executables and libraries

**You write:**

```python
from cmakeless import Project

project = Project("mygame", version="1.0.0", cpp_std=23)

engine = project.add_library(
    "engine",
    sources=["src/engine/*.cpp"],
    public_headers="include/",
    kind="static",  # "static" | "shared" | "header_only"
)

app = project.add_executable("mygame", sources=["src/main.cpp"])
app.link(engine)
```

**We handle:** `cmake_minimum_required` and version policy selection, `project()` declaration, `add_library`/`add_executable`, `target_compile_features(... cxx_std_23)`, `target_include_directories` with correct `PUBLIC`/`PRIVATE`/`INTERFACE` visibility and build/install interface generator expressions, position-independent code for shared libraries, and export macros on Windows (`__declspec(dllexport)` header generation).

Glob patterns are expanded _by CMakeless in Python_ and validated: a pattern that matches zero files is a `ConfigurationError` at freeze time, not a silent empty target.

### Linking with intent, not keywords

`app.link(engine)` links privately by default (the common case for executables). Library-to-library linking states visibility as a plain argument, with the correct CMake keyword chosen for you:

```python
engine.link(math_lib, public=True)  # users of engine also need math_lib
engine.link(zlib_dep)  # implementation detail, stays private
```

No more guessing among `PUBLIC`, `PRIVATE`, and `INTERFACE`: `public=True` when your headers expose it, nothing otherwise. Header-only libraries pick `INTERFACE` automatically because there is no other correct answer.

### Private headers and a per-target standard

```python
engine.include_dirs("src/engine/internal")  # PRIVATE, never exposed to consumers
engine.cpp_std = 17  # overrides the project's default for this target only
```

`include_dirs()` is the private counterpart to `public_headers=`: for the internal headers a target's own sources need but consumers never should. `cpp_std` lets one target compile against a different standard than the rest of the project (a vendored C++17 core underneath a C++23 app), without a second `Project`.

### Subprojects (Composite)

```python
project.add_subproject("tools/asset_packer")  # its own cmakelessfile.py
```

Replaces `add_subdirectory` plus the folkloric knowledge about variable scoping across directories. Each subproject is a self-contained `Project`; the parent composes them.

---

## 2. Dependencies: One Line, Any Backend

**You write:**

```python
app.depends("fmt/10.2.1")
app.depends("boost/1.84.0", components=["asio", "beast"])
```

**We handle:** the entire acquisition strategy, behind an Adapter interface (see [ARCHITECTURE](ARCHITECTURE.md#design-patterns-named)):

- system packages via `find_package` when present and version-compatible,
- source builds via `FetchContent` with pinned URL and hash,
- **vcpkg** or **Conan** when the project opts in (`project.package_manager = "vcpkg"`),
- generation of the corresponding manifest (`vcpkg.json`, `conanfile.txt`) so the package manager's own tooling still works,
- packages **provided** by a tool that drives cmakeless (a Conan recipe, a prepared image) with `project.package_manager = "provided"`: plain `find_package()`, no fetch, no lockfile (see [section 22](#22-conan-recipes-and-provided-packages)).

```mermaid
flowchart TD
    Start(["app.depends fmt/10.2.1"]) --> Manager{"project.package_manager?"}

    Manager -- "vcpkg" --> Vcpkg["vcpkg adapter:<br/>generate/update vcpkg.json,<br/>wire the vcpkg toolchain file"]
    Manager -- "conan" --> Conan["Conan adapter:<br/>generate/update conanfile.txt,<br/>run the Conan install step"]
    Manager -- "provided" --> Provided["find_package() only:<br/>the driving tool owns versions and pins"]
    Manager -- "unset (default)" --> FindPkg{"find_package(fmt)<br/>found and version-compatible?"}

    FindPkg -- "yes" --> System["Link the system package's real target: fmt::fmt"]
    FindPkg -- "no" --> Fetch["FetchContent, pinned to an exact URL and hash"]

    Vcpkg --> Lock[["Write cmakeless.lock"]]
    Conan --> Lock
    System --> Lock
    Fetch --> Lock
```

What that one line replaces in raw CMake: the `find_package`-or-`FetchContent` fallback dance, `FetchContent_Declare`/`FetchContent_MakeAvailable` ceremony, remembering the exported target name (`fmt::fmt` is not `fmt`), and toolchain-file plumbing for vcpkg.

Resolution runs in parallel threads on free-threaded Python, one per dependency. And every resolution (except in `"provided"` mode, where another tool owns the pins) writes `cmakeless.lock`, so CI and teammates get byte-identical dependency trees.

```python
project.dependencies.lock()  # refresh the lockfile explicitly
```

### Extending the registry

The built-in registry has grown from ten packages to over forty, spanning general-purpose (Abseil, Protobuf, gRPC, OpenSSL, Eigen, glm, TBB, yaml-cpp, ...), gaming (SDL2, GLFW, Vulkan, Dear ImGui, EnTT, ...), and finance/engineering staples (QuantLib, OpenCV, Ceres, PROJ, ...), and it is still a seed, not a ceiling. Teach CMakeless about your own packages, once, in either of two ways:

```python
import cmakeless
from cmakeless import RegistryEntry

cmakeless.register_dependency(
    "mylib",
    RegistryEntry(cmake_name="MyLib", targets=("mylib::mylib",), vcpkg_name="mylib"),
)
```

or ship it as an installed plugin distribution, discovered automatically without any per-project code:

```toml
# pyproject.toml of a plugin package
[project.entry-points."cmakeless.registry"]
mylib = "my_plugin:registry_entries"   # a zero-argument callable returning RegistryEntry or dict[str, RegistryEntry]
```

An explicit `register_dependency()` call always wins over a plugin-supplied entry, and a plugin never overrides a built-in package.

---

## 3. Compiler Settings Without Flag Archaeology

**You write:**

```python
project.warnings = "strict"  # or "default", "none"
project.optimize = "release"  # per-preset, see section 6
app.sanitize = ["address", "undefined"]
project.lto = True
```

**We handle:** the per-compiler translation tables. `warnings="strict"` becomes `/W4 /permissive-` for MSVC-syntax compilers (cl and clang-cl, detected by frontend, not compiler id) and `-Wall -Wextra -Wconversion -Wsign-conversion -pedantic` for GCC/Clang; `warnings="max"` adds the cpp-best-practices set (`-Wshadow`, `-Wold-style-cast` on C++ only, `/w14242` and friends), and `project.warnings_as_errors = True` turns on `COMPILE_WARNING_AS_ERROR`, which `cmake --compile-no-warning-as-error` still relaxes locally. Fetched dependencies are `SYSTEM`, so their headers never trip your flags. Sanitizer flags are applied to both compile and link steps (the half-applied-sanitizer bug is not reproducible through this API), checked against the active compiler, and rejected with a clear `ToolchainError` where unsupported (for example ASan+MSVC edge cases). LTO maps to `INTERPROCEDURAL_OPTIMIZATION` with the CMake policy dance included.

Escape hatches keep full control local and explicit:

```python
app.compile_options("-march=native", when="gcc|clang")
app.link_options("-Wl,--as-needed", when="gcc|clang")
app.define("GAME_MAX_PLAYERS", 8)
```

`ccache`/`sccache` are auto-detected and wired as compiler launchers (Makefiles, Ninja, and Ninja Multi-Config generators) unless disabled: `project.cache = False`.

### Conditions, typed instead of stringly

The `"gcc|clang"` string above is still valid (kept as sugar), but `When` gives you the same guard for platforms, build configurations, and your own project options, composed with `&`/`|`/`~`:

```python
from cmakeless import When

app.define("USE_D3D12", when=When.platform("windows"))
app.compile_options("-march=native", when=When.compiler("gcc", "clang"))
app.define("ENABLE_TRACING", when=When.config("Debug"))
```

One factory set, one mechanism: CMakeless decides internally whether a condition becomes a generator expression or an `if()` block, so you never have to.

### Project options

```python
gui = project.option("MYLIB_BUILD_GUI", default=True, help="Build the Qt front-end")
app.define("HAS_GUI", when=When.option(gui))
```

`project.option(...)` declares a real CMake cache variable (`option()` for booleans, `set(... CACHE ...)` otherwise), discoverable without reading a single line of `cmakelessfile.py`:

```bash
$ cmakeless options
[cmakeless] MYLIB_BUILD_GUI (bool, default=True): Build the Qt front-end
```

Combine it with a condition (`When.option(gui)`), or override it per preset (section 6).

### Precompiled headers and unity builds

```python
engine.pch = ["<vector>", "src/engine/pch.hpp"]
engine.unity = True
```

**We handle:** `target_precompile_headers()` (system headers verbatim, project headers quoted) and the `UNITY_BUILD` target property, both rejected with a clear error on header-only libraries, which compile nothing.

---

## 4. Testing as a First-Class Verb

**You write:**

```python
tests = project.add_test(
    "engine_tests",
    sources=["tests/*.cpp"],
    framework="gtest",  # the default; or "catch2", "doctest", "none"
)
tests.link(engine)
```

```bash
$ cmakeless test
```

**We handle:** fetching the framework (via section 2), `enable_testing()`, CTest registration with per-test-case discovery (`gtest_discover_tests`/`catch_discover_tests`), correct runtime path setup so shared-library tests run on Windows without PATH rituals, and result reporting back into Python via the driver.

Sanitized test runs are one argument: `cmakeless test --sanitize=address`.

---

## 5. Python and C++ Interop, Because That Is the Point

**You write:**

```python
bindings = project.add_python_module(
    "mygame_core",
    sources=["src/bindings.cpp"],
    binding="pybind11",  # the default
)
bindings.link(engine)
```

**We handle:** locating the Python development headers of the _invoking_ interpreter, fetching pybind11 or nanobind (pinned in `cmakeless.lock` like any dependency), the module target boilerplate through the backend's own `pybind11_add_module`/`nanobind_add_module`, correct extension suffixes per platform, `.pyi` stub generation (nanobind), and, since CMakeless itself is Python, the module lands importable in your current environment after `project.build()`.

This is the flagship of the whole idea: the tool that builds your C++ is already inside the interpreter that will import it.

### A stable, deterministic version floor

The generated `find_package(Python ...)` version does **not** depend on whichever interpreter happens to run `cmakeless`: it defaults to CMakeless's own supported floor, so two developers (or a developer and CI) with different Python versions installed get byte-identical `CMakeLists.txt` for the same `cmakelessfile.py`. Raise it explicitly when a module needs newer C API surface:

```python
bindings = project.add_python_module(
    "mygame_core", sources=["src/bindings.cpp"], python_version="3.13"
)
```

Multiple Python modules with different `python_version=` floors combine to the highest one requested, since `find_package(Python X.Y ...)` already means "X.Y or newer."

---

## 6. Presets, Configurations, and Toolchains

**You write:**

```python
from cmakeless import Preset, Toolchain

project.add_preset(Preset("debug", optimize="none", sanitize=["address"]))
project.add_preset(Preset("release", optimize="release", lto=True))
project.add_preset(
    Preset(
        "ci",
        inherits="release",
        options={"MYLIB_BUILD_GUI": False},
        env={"CI": "1"},
    )
)

project.add_toolchain(Toolchain.from_file("cmake/rpi4.toolchain.cmake"))
project.add_toolchain(Toolchain("arm64-linux", compiler="aarch64-linux-gnu-g++"))
```

```bash
$ cmakeless build --preset release
```

**We handle:** generation of `CMakePresets.json` (so CLion, Visual Studio, and VS Code pick up your presets natively), per-preset build directories (out-of-source always, no in-source builds possible by construction), multi-config generator support on Windows, toolchain-file generation for the simple cross cases while accepting your existing toolchain files unchanged for the hard ones, and per-preset cache-variable overrides (`options=`, validated against declared `project.option()`s), environment blocks (`env=`), and inheritance (`inherits=`, cycle-checked).

On free-threaded Python, configuring multiple presets runs concurrently.

---

## 7. Install and Packaging

**You write:**

```python
project.install(app)
project.install(engine, headers=True)
project.package(formats=["zip", "deb"])  # CPack, when you want it
```

**We handle:** `install(TARGETS ...)` with GNUInstallDirs-correct destinations, header set installation, export sets and `Config.cmake` generation so _other_ CMake users can `find_package(mygame)` your library, version-compatibility files, and CPack configuration for the requested formats. This paragraph of Python replaces the single most copy-pasted hundred lines in the CMake ecosystem.

---

## 8. Tooling Integration by Default

No opt-in required, because there is no reason not to want these:

- **`compile_commands.json`** is always exported and symlinked/copied to the project root: clangd, clang-tidy, and every editor just work.
- **IDE projects for free.** Since the output is honest CMake, CLion, Visual Studio, Qt Creator, and VS Code's CMake Tools open the project natively. CMakeless does not need IDE plugins to be usable inside every IDE.
- **`cmakeless init`** scaffolds a new project (directory layout, `cmakelessfile.py`, `.gitignore`, a hello-world target) in one command.
- **Structured build feedback.** The driver consumes the CMake File API, so `project.targets_info()` returns real Python objects describing the configured build, and progress events stream to the console (or your own Observer) instead of raw log walls.
- **Shell completion.** `cmakeless --install-completion` wires tab completion for verbs and flags into bash, zsh, fish, or PowerShell. The CLI is built on [Typer](https://typer.tiangolo.com/), CMakeless's one runtime dependency.

---

## 9. The Escape Hatch

The 1% rule: anything we do not model must still be reachable, locally and visibly.

```python
engine.raw_cmake("set_property(TARGET engine PROPERTY JOB_POOL_COMPILE heavy_jobs)")
project.raw_cmake_file("cmake/legacy_weirdness.cmake")
```

Raw snippets are emitted verbatim into the generated file, clearly fenced with comments naming their `cmakelessfile.py` origin. The escape hatch is deliberately a little ugly: if you find yourself using it often, that is a feature request we want to hear about (see [CONTRIBUTING](https://github.com/bbalouki/cmakeless/blob/main/CONTRIBUTING.md)). Precompiled headers and unity builds used to be the flagship example here (section 3 now models them directly); this is the up-to-date version of "still genuinely unmodeled."

---

## 10. Custom Build Steps

**You write:**

```python
gen = project.add_command(
    output=["generated/version.cpp"],
    command=["python", "tools/gen_version.py", "--out", "generated/version.cpp"],
    depends=["tools/gen_version.py"],
    comment="Generating version.cpp",
)
app.add_sources(gen)  # wires the dependency edge; no special CMake syntax needed

project.add_custom_target(
    "cook-assets",
    command=["python", "tools/cook.py", "assets/", "--out", "cooked/"],
    depends=[assets_manifest],
)
```

**We handle:** `add_custom_command(OUTPUT ...)` and `add_custom_target(...)` wiring, always with `VERBATIM`, so commands are argument lists, never shell strings, portable across cmd/POSIX by construction and immune to injection. Passing a `Command` handle to `add_sources()` or to another command's/custom target's `depends=` keeps the dependency graph validated in Python: a command whose output nothing consumes is a freeze-time warning, not a silent gap.

This is the answer to "does CMakeless support custom build steps": code generation, asset cooking, shader compilation, anything `add_custom_command`/`add_custom_target` would do by hand, now typed and validated.

---

## 11. CMake Reflection and Introspection

**You write:**

```python
summary = project.include("cmake/print_build_summary.cmake")
summary.call("print_build_summary", "mygame")  # validated against what the file defines
version = summary.variable("PROJECT_HELPER_VERSION")  # read a value it defines back into Python

checks = project.include_module("CheckCXXCompilerFlag")  # a real built-in CMake module
checks.call("check_cxx_compiler_flag", "-Wall", "HAS_WALL")
```

**We handle:** running real CMake immediately, the moment `include()`/`include_module()` is called, to discover the file's or module's functions, macros, and variables (script mode first, falling back to a throwaway configure for the commands script mode rejects, such as `add_library()`), plus a second, best-effort throwaway configure to discover any targets it declares. `mod.call(...)` is validated against what was actually found, case-insensitively (matching CMake's own function-name rules), before anything is emitted, and its calls land right after the `include()` in the exact order you wrote them, since a CMake function call's side effects can be order-dependent. Never a hand-written CMake-language parser: CMakeless asks CMake, the same way `targets_info()` already does.

This is the one exception to "generating `CMakeLists.txt` never needs CMake": there is no honest way to know what a `.cmake` file defines without running CMake on it, so CMake must be on `PATH` the moment `include()`/`include_module()` is called, not just at build time.

### Reading back the resolved build

```python
info = project.cmake_info()
print(info.generator, info.system_name, info.system_processor)
for compiler in info.compilers:
    print(compiler.language, compiler.compiler_id, compiler.compiler_version)
```

**We handle:** a post-configure read of the resolved generator, compiler ID/version per language, system name/processor, and this project's own declared `project.option()`s' final values (after any `-D` override or preset `options=` override has been applied by CMake itself), via the same CMake File API pattern `targets_info()` uses. No `--trace-expand`, no scraping `CMakeCache.txt` by hand.

### Querying any CMake variable

```python
cmake = project.cmake_globals()

if hasattr(cmake, "ANDROID"):
    app.link(android_only_dep)
elif hasattr(cmake, "APPLE"):
    app.link(apple_only_dep)

print(cmake.CMAKE_CXX_COMPILER_ID)
```

**We handle:** a throwaway CMake configure, run immediately when `cmake_globals()` is called, that dumps every variable CMake itself defined, name to value, and hands them back as attributes. Unlike `cmake_info()`, which reads a fixed set of fields after your real project has configured, `cmake_globals()` answers "any CMake variable," including the platform-detection ones (`WIN32`, `UNIX`, `APPLE`, `ANDROID`, `IOS`, `MSVC`, ...) that only exist as a side effect of a real `project()` call.

The one rule worth internalizing: `hasattr(cmake, name)` mirrors CMake's `if(DEFINED name)`, never `if(name)`. `WIN32`/`APPLE`/`ANDROID` and friends are only ever _set_, by CMake itself, on the matching platform or toolchain; they are never defined-and-false anywhere else. That is exactly why `hasattr()` is the right question: it runs at description time, before a line of `CMakeLists.txt` is written, so its answer can steer `target.link(...)`, `target.define(...)`, or any other Python-level decision in the rest of your script.

Pass a registered toolchain to see the platform it targets, since a bare `Project` has no single "active toolchain" outside of what individual presets reference:

```python
cmake = project.cmake_globals(toolchain=Toolchain.android(ndk="/opt/android-ndk", abi="arm64-v8a"))
assert hasattr(cmake, "ANDROID")
```

Results are cached per toolchain, so calling `cmake_globals()` again with the same argument reuses the first probe instead of reconfiguring.

---

## 12. Portability: Toolchains, Supply Chain, and Diagnostics

The industries-readiness release: gaming, finance, engineering, and aerospace shops all cross-compile, all care where their dependencies come from, and all lose a morning to "works on my machine."

### A curated toolchain gallery

**You write:**

```python
from cmakeless import Preset, Toolchain

project.add_toolchain(Toolchain.arm_none_eabi(cpu="cortex-m4"))
project.add_toolchain(Toolchain.ios(platform="OS64", deployment_target="13.0"))
project.add_toolchain(Toolchain.android(ndk="/opt/android-ndk", abi="arm64-v8a"))
project.add_toolchain(Toolchain.emscripten())  # reads the EMSDK environment variable

project.add_preset(Preset("device", toolchain="ios-os64"))
```

**We handle:** each entry builds on the same two `Toolchain` primitives (a generated compiler/system-name description, or a wrapped SDK toolchain file) that `Toolchain.from_file()`/`Toolchain(...)` already use, seeded with the cache variables the platform actually needs (`ANDROID_ABI`/`ANDROID_PLATFORM`, `CMAKE_OSX_SYSROOT`/`CMAKE_OSX_ARCHITECTURES`, `-mcpu`/`CMAKE_TRY_COMPILE_TARGET_TYPE` for bare metal). `abi`/`platform` typos are rejected immediately, at the call site, the way `When.compiler(...)` already validates its tokens; Android and Emscripten wrap the NDK's/SDK's own toolchain file (existence checked at freeze time, same as `Toolchain.from_file()`), so cross-compiling is never a hand-written toolchain file away.

Registering a toolchain never requires its SDK to be installed; only building with it (an active `--preset` referencing it) does.

### Supply chain: bills of materials, vendoring, and offline builds

**You write:**

```bash
$ cmakeless lock                         # resolve and pin every dependency, as always
$ cmakeless sbom --format cyclonedx      # or --format spdx
$ cmakeless vendor                       # download every locked archive
$ cmakeless build --offline              # resolve from the vendored copies, no network
```

**We handle:** `cmakeless sbom` reads `cmakeless.lock`'s already-complete inventory and writes a CycloneDX 1.5 or SPDX 2.3 document, no re-resolution or network needed. `cmakeless vendor` downloads and hash-verifies every fetchable locked package, then records the local copy in `cmakeless.mirror.json`. `--offline` refuses to fetch anything not already available: the default backend resolves from the lockfile, the mirror map, or a registry-curated hash (a clear `DependencyError` names `cmakeless vendor` as the fix otherwise); the vcpkg backend checks its `vcpkg_installed` output is already populated before letting configure run; the Conan backend passes `--build=never` so Conan itself refuses anything not already cached. The mirror substitution only ever changes what a _build_ fetches from, `cmakeless.lock` keeps recording the canonical upstream URL, so it stays portable and committable.

### Static analysis, wired in

**You write:**

```python
project.lint(clang_tidy=True, iwyu=False)  # every compiled target
vendored_core.lint(clang_tidy=False)  # this one library opts out
strict_lib.lint(clang_tidy=["clang-tidy", "-checks=-*,modernize-*"])
```

**We handle:** `CXX_CLANG_TIDY`/`CXX_INCLUDE_WHAT_YOU_USE` target properties, set from the project-wide default unless a target calls its own `lint()`, which always wins (including opting out with `False`). Header-only libraries are silently skipped: they compile nothing, so there is nothing to lint.

### `cmakeless doctor`

```bash
$ cmakeless doctor
[cmakeless] doctor

  build
    cmake                ok      3.29.2 (>= 3.25 required)
    compiler             ok      found at /usr/bin/c++
    generator            ok      ninja

  code quality
    cppcheck             missing not found on PATH
                                 unlocks: a second static analyzer in 'cmakeless lint' and 'cmakeless check'
                                 install: sudo apt install cppcheck
```

**We handle:** one command, no `cmakelessfile.py` required, that lists every tool CMakeless can drive, grouped by purpose: whether it is installed, what it unlocks, and the command that installs it on this platform. It also reports CMake's version, the compiler, the generator CMakeless would auto-select, and network reachability. Only a missing or outdated `cmake` fails the command. `--json` prints the same for scripts.

---

## 13. C++20 Modules

**You write:**

```python
project = Project("mygame", version="1.0.0", cpp_std=23)

geometry = project.add_library("geometry", modules=["src/geometry.cppm"])

app = project.add_executable("mygame", sources=["src/main.cpp"])
app.link(geometry)
```

```cpp
// src/main.cpp
import geometry;
```

**We handle:** the `target_sources(... FILE_SET CXX_MODULES ...)` block that tells
CMake to scan these files and order compilation by their import graph, the
`PUBLIC` visibility a library's interfaces need so consumers can import them
(`PRIVATE` for an executable, where nothing can), and the CMake version floor.

A module interface is not a header. There is no include directory to declare, no
include guard to write, and no separate declaration and definition: a module-only
library needs no `sources=` at all.

### The floor moves only for projects that use them

`FILE_SET CXX_MODULES` needs CMake 3.28, but raising the floor for everyone to
buy a feature most projects do not use is not a trade we will make. So the floor
is computed per project: declare a module interface anywhere in the tree and the
generated file says `cmake_minimum_required(VERSION 3.28)`; declare none and it
still says `3.25`, byte for byte as before.

Modules also need a generator that scans for dependencies (Ninja, Ninja
Multi-Config, or Visual Studio; not Makefiles or Xcode). `cmakeless doctor`
reports whether the local machine qualifies:

```bash
$ cmakeless doctor
[cmakeless] doctor
  cmake      ok     3.31.0 (>= 3.25 required)
  generator  ok     ninja
  modules    ok     cmake 3.31.0 with ninja
```

### What we check before CMake ever runs

Declaring modules turns on a few freeze-time checks, each with the usual
what/where/what-next message: the target must compile as C++20 or later, a file
cannot be declared as both a source and a module interface, and a header-only
library cannot declare one at all (an `INTERFACE` library compiles nothing).

**Installing modules:** `project.install(geometry)` ships the interface units
through `FILE_SET CXX_MODULES DESTINATION ...` and exports them with
`CXX_MODULES_DIRECTORY`, so another project can `import geometry;` after
`find_package()`. CMake supports this with Ninja (the Visual Studio generator
cannot yet install module information).

**Deferred, honestly:** `import std` is still behind CMake's
`CMAKE_EXPERIMENTAL_CXX_IMPORT_STD` gate (checked against CMake 4.4), whose
UUID changes every release; it lands when the gate is gone.

---

## 14. Every Language, Every Linker

**You write:**

```python
from cmakeless import Imported, Project, System, When

project = Project("fw", cpp_std=20, c_std=11)
firmware = project.add_executable("fw", sources=["src/main.cpp", "src/hal.c", "src/startup.S"])
firmware.link(System.threads())
firmware.link(System.library("ws2_32"), when=When.platform("windows"))
firmware.link(System.framework("Metal"))  # inert off Apple platforms
firmware.link(Imported("Vulkan::Vulkan"))
```

**We handle:** `project(... LANGUAGES CXX C ASM)` inferred from suffixes (C, ASM, MASM, CUDA, HIP, ISPC, Fortran, Objective-C/C++), `c_std_11` only on targets that compile C, C-family flags kept away from CUDA and assembler sources, `find_package(Threads)`, and `$<LINK_LIBRARY:FRAMEWORK,...>` behind an Apple-platform guard. A misspelled suffix prints a notice instead of being silently ignored.

---

## 15. Profiles and CPU Targeting

**You write:**

```python
from cmakeless import Cpu, Profile, Project

project = Project("pricer", cpp_std=23, profile=Profile.hardened() | Profile.reproducible())
engine = project.add_executable("engine", sources=["src/*.cpp"])
engine.profile = Profile.low_latency()
engine.cpu = Cpu.x86_64(level="v3")  # -march=x86-64-v3, /arch:AVX2
```

| Profile                                  | What it turns on                                                                                                                                                                          |
| ---------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `hardened()`                             | `_FORTIFY_SOURCE=3` (optimized configs), `-fstack-protector-strong`, `-fstack-clash-protection` and full RELRO on Linux, `-fcf-protection` and `/CETCOMPAT` on x86, `/sdl /guard:cf`, PIE |
| `reproducible()`                         | `-ffile-prefix-map` for source and build trees, `-Wdate-time`, `/Brepro`                                                                                                                  |
| `low_latency()`                          | `-O3`/`/O2 /Ob3` in optimized configs, frame pointers kept, `-fno-plt` on Linux, IPO where supported                                                                                      |
| `embedded(exceptions=False, rtti=False)` | section garbage collection per linker family, `-Os`, a linker map file                                                                                                                    |
| `safety_critical()`                      | `reproducible()` plus warnings as errors and no UB-exploiting aliasing optimizations                                                                                                      |

Every flag is plain data, visible in the generated file and in `cmakeless explain <target>`. Profiles are configuration hygiene, not certification.

---

## 16. A Product, Not Just a Binary

```python
lib = project.add_library(
    "mathx",
    sources=["src/*.cpp"],
    public_headers="include/",
    kind="shared",
    version="1.2.0",
    soversion="1",
)
lib.visibility = "hidden"
project.install(app, component="runtime", rpath="relative", runtime_dependencies=True)
project.install(lib, headers=True, component="dev")
project.install_files("share/", destination="share/mathx")
project.export(cmake=True, cps=True, pkg_config=True)
project.package(
    formats=["zip", "deb", "wix"],
    vendor="Acme",
    contact="ops@acme.com",
    license_file="LICENSE",
    deb_depends=["libc6"],
)
project.sign(
    windows=Signing.signtool(cert_env="WIN_CERT"),
    macos=Signing.codesign(identity_env="APPLE_IDENTITY"),
)
```

**We handle:** `VERSION`/`SOVERSION`, hidden visibility, `INSTALL_RPATH` of `$ORIGIN`/`@loader_path`, `RUNTIME_DEPENDENCY_SET` (system DLLs excluded), a Common Package Specification file through `install(PACKAGE_INFO ...)` (floor raised to 4.3 for that project only), a `.pc` file, `CPACK_*` metadata, a stable WiX upgrade code derived from the project name, and an install-time signing script that only ever reads credentials from environment variables. Also: `kind="object"`, `kind="plugin"`, `output_name`, `gui`, `msvc_runtime`, `linker_script`, `map_file`, and `post_build(...)` with `target.file`.

---

## 17. Tests You Can Operate

```python
tests = project.add_test("engine_tests", sources=["tests/*.cpp"], timeout=60, labels=["unit"])
tests.fixtures_required = ["database"]
tests.serial = True  # a hardware-in-the-loop rig
```

```bash
$ cmakeless test --label unit --filter Physics --repeat 3 --junit report.xml
```

Properties reach every discovered case (escaped for the discovery functions), and JUnit results come back as `TestFinished` observer events.

---

## 18. Supply-Chain Evidence

```python
project = Project("ledger", cpp_std=20, supply_chain="strict")
project.allow_system("openssl")
```

```bash
$ cmakeless audit                 # how every pin was obtained
$ cmakeless audit --approve fmt   # record a human review of a first-use pin
$ cmakeless lock --package fmt    # refresh one pin, keep the rest
$ cmakeless evidence              # manifest, toolchain, SBOM, SLSA provenance, hashes, JUnit
$ cmakeless verify                # build twice, compare every output bit for bit
```

**We handle:** `pin_source` in `cmakeless.lock` (`registry`, `user`, `tofu`, `reviewed`), strict mode refusing first-use pins, plain HTTP, and unlisted system packages; reproducible SBOMs (identifiers derived from the lock, `SOURCE_DATE_EPOCH` or the commit time); streamed, retried downloads that honor `HTTPS_PROXY` and `SSL_CERT_FILE`.

---

## 19. Quality Verbs

```bash
$ cmakeless coverage                       # HTML and Cobertura via gcovr
$ cmakeless fuzz fuzz_parse --time 60      # project.add_fuzz_target(...), libFuzzer
$ cmakeless pgo --train "build/pgo-generate/bench"
$ cmakeless profile                        # slowest steps, costliest headers, Perfetto trace
$ cmakeless lint --report sarif -o lint.sarif
$ cmakeless matrix --presets debug,release,asan
```

`project.lint(clang_tidy=Rules.misra_cpp_2023() | Rules.cert(), cppcheck=True)` wires compliance-oriented checks into the build; `project.add_shaders("shaders/*.hlsl", compiler="dxc", profile="ps_6_6", output="shaders")` and `project.add_assets(...)` build game content as ordinary validated build steps. Each instrumented run gets its own build tree.

---

## 20. A Way In, and a Way Around

```bash
$ cmakeless import --check          # existing CMakeLists.txt to cmakelessfile.py, proven equal
$ cmakeless init --template embedded
$ cmakeless explain cmakelessfile.py:14
$ cmakeless diff --exit-code        # fail CI when a committed CMakeLists.txt is stale
$ cmakeless run app -- --flag
$ cmakeless build --target app -j 8 --config Release -v --fresh -D FEATURE=ON --json
```

The importer reads the CMake File API codemodel (never CMake text) and marks what it cannot express with `# TODO(import)`. Templates: `app`, `library`, `game`, `embedded`, `python-ext`, `low-latency`, plus any installed `cmakeless.templates` plugin. `--json` streams every progress event as one JSON line for IDEs and CI.

**Workspaces:** a `cmakelessworkspace.py` with `Workspace(lockfile=...)` and `ws.add("engine")` builds several projects against one lockfile, with `--project NAME` and `--affected-since origin/main`. **Caches:** `project.cache = Cache.sccache(backend="s3", bucket_env="SCCACHE_BUCKET")`. **Plugins:** `target.extend("name", ...)` runs an installed `cmakeless.extensions` plugin, its output fenced with the plugin's name and version.

---

## 21. Tests for the Build Itself

Build scripts are code that almost nobody tests. A `cmakelessfile.py` is Python, so it can be:

```python
from cmakeless import load_project


def test_every_target_is_hardened() -> None:
    project = load_project("cmakelessfile.py")  # no CMake, no compiler, no files written
    assert project.target("app").links_to("fmt::fmt")
    for name in project.target_names:
        assert "/guard:cf" in project.target(name).cmake()


def test_the_generated_cmake_matches_the_snapshot(cmake_snapshot) -> None:
    cmake_snapshot()  # pytest --update-cmake-snapshots to record
```

**We handle:** loading the description in description mode (its `project.build()` only registers the project), read-only `ProjectView` and `TargetView` objects (`kind`, `sources`, `links`, `defines`, `links_to()`, and the exact CMake each target contributes), in-memory generation with offline dependency resolution that never rewrites `cmakeless.lock`, and a pytest plugin with the `cmake_snapshot` fixture that records one file per generated file, fails with a unified diff on any change, and ignores the cmakeless version so upgrades alone never break snapshots. Every `cmakeless init` template ships `tests/test_build_description.py`, and its CI runs it before the build. Guide: [Testing build descriptions](testing.md).

---

## 22. Conan Recipes and Provided Packages

```python
class GreeterRecipe(ConanFile):
    requires = "fmt/11.2.0"
    generators = "CMakeDeps", "CMakeToolchain"

    def generate(self):
        from cmakeless import project_from_conanfile

        project = project_from_conanfile(self)
        project.add_executable("greeter", sources=["src/main.cpp"]).depends("fmt")
        project.generate()
```

**We handle:** the project root, name, version, and C++ standard from the recipe and its profile; every host package declared under the config-file and target names CMakeDeps generates (honouring `cmake_file_name` and `cmake_target_name`); `depends("fmt")` taking the version from the graph and rejecting a contradicting one; plain `find_package()` calls (version omitted where CMake cannot compare it); and no `cmakeless.lock`, because Conan owns the pins. Conan keeps the build lifecycle, and cmakeless never imports Conan. Outside Conan, `project.dependencies.provide("fmt", "11.2.0")` with `package_manager = "provided"` serves any tool that installs packages first. Guide: [Conan recipes](conan.md).

---

## 23. One Toolchain: Checks, Docs, and Profiling

**You write:**

```python
from cmakeless import Project, Quality, Rules

project = Project(
    "mygame",
    cpp_std=23,
    quality=Quality(tidy=Rules.core_guidelines(), threads=True, min_coverage=80),
)
```

```bash
$ cmakeless check            # everything the policy asks for, in one report
$ cmakeless check --fix      # apply clang-tidy and clang-format fixes first
$ cmakeless check --strict   # CI: a check that proved nothing is a failure
$ cmakeless format           # clang-format, with a built-in style
$ cmakeless docs --open      # Doxygen, with no Doxyfile
$ cmakeless perf mygame      # samply, perf, or callgrind on an optimized build
$ cmakeless hook             # check before each commit
$ cmakeless skill            # teach a coding assistant to use all of this
```

**We handle:** finding the project's own files and leaving out dependencies, vendored code, and build trees; a built-in clang-format style and clang-tidy rule set when the project has no config file, and its own file when it has one; one build tree per kind of run; running analyzers in parallel; leaving out sanitizers the compiler does not ship, and saying so; making undefined behavior fail a test rather than only print; the runtime libraries sanitizers and fuzzers need on Windows; and a single report where a check that did not run is never shown as passed. Guide: [The C++ toolchain](toolchain.md).

---

## What CMakeless Will Not Do

Boundaries, stated as promises (see also the non-goals in [ROADMAP](ROADMAP.md)):

- **It will not reimplement the tools it drives.** Compilation and incremental rebuilds belong to CMake and Ninja, formatting to clang-format, analysis to clang-tidy and cppcheck. They are better at it than anything we would write.
- **It will not invent a DSL.** `cmakelessfile.py` is plain Python forever.
- **It will not hold your project hostage.** The generated CMake is readable, committable, and standalone. Deleting CMakeless from your toolchain must always be a boring afternoon, not a migration project.
