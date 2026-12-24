# CMakeless Examples

Runnable projects, smallest first. Each one builds with either entry point:

```console
$ python cmakelessfile.py   # the script is the tool
$ cmakeless build           # the CLI finds cmakelessfile.py and runs it
```

The one exception is `19_conan_recipe`, where Conan drives the build:
`conan build . --build=missing`, with cmakeless installed in Conan's Python.

| Example | Shows |
|---|---|
| [01_hello](01_hello/) | The 5-line cmakelessfile.py: one executable, one source file. |
| [02_library](02_library/) | A static library with public headers, glob sources, strict warnings, defines, linking, a private `include_dirs()`, and a compiler-guarded `link_options()`. |
| [03_subprojects](03_subprojects/) | A parent project composing a self-contained subproject. |
| [04_dependencies](04_dependencies/) | An external package in one line: `app.depends("fmt/10.2.1")`, resolved through the find_package-then-FetchContent fallback and pinned in `cmakeless.lock`. |
| [05_testing](05_testing/) | Testing as a verb: `add_test(..., framework="catch2")` picks Catch2 over the default GoogleTest, fetches it, registers every case with CTest, and `cmakeless test` runs the suite (add `--sanitize=address` for a sanitized run). |
| [06_ship](06_ship/) | Everything that ships: sanitized and LTO `Preset`s in `CMakePresets.json`, `install()` with export sets and `Config.cmake`, and `package()` producing archives via CPack. |
| [07_python_module](07_python_module/) | Python and C++ interop: `add_python_module(...)` (pybind11 by default) builds a real 2D-vector `Vec2` class, operators, properties, and C++ exceptions that surface as Python `ValueError`, importable right after the build. |
| [08_capstone](08_capstone/) | The whole surface in one project: a `stats` library (private `fmt` dep) shipped as a CLI, a **GoogleTest** suite, and a **pybind11** module, plus presets, install/export, CPack, and a live `Observer`. Not a toy. |
| [09_build_language](09_build_language/) | The full language unlock and custom-build-steps surface: `project.add_command(...)` runs a code-generation step whose output feeds a target's `add_sources()`, `project.add_custom_target(...)` runs an always-on asset-cooking step, `project.option(...)` declares a real CMake cache variable, `When.option(...)`/`When.config(...)`/`When.platform(...)` gate defines, a `When.compiler(...)`-guarded `link_options()`, a precompiled header and a unity build, and a `release`/`ci` `Preset` pair with `options=`, `env=`, and `inherits=`. |
| [10_cmake_interop](10_cmake_interop/) | CMake reflection and introspection: `project.include(...)` reflects a small hand-written `.cmake` helper (its function and variable discovered by running real CMake, never a hand-written parser) and `mod.call(...)`/`mod.variable(...)` use what it found; `project.include_module(...)` reflects the real built-in `CheckCXXCompilerFlag` module the same way; `project.cmake_info()` reads the resolved generator, compiler, and system back from CMake's File API after configure. |
| [11_portability](11_portability/) | The portability release: a curated `Toolchain` gallery (`Toolchain.arm_none_eabi()`, `Toolchain.ios()`, and, when their SDKs are present, `Toolchain.emscripten()`/`Toolchain.android(ndk=...)`) each registered alongside a preset that references it, and `project.lint(clang_tidy=True)` wired in when clang-tidy is on PATH. The default `python cmakelessfile.py`/`cmakeless build` only ever builds for the host; try `cmakeless doctor` (checks cmake/generator/ccache/vcpkg/Conan/network, no project needed), `cmakeless lock && cmakeless sbom --format spdx` (a CycloneDX/SPDX bill of materials from `cmakeless.lock`), and `cmakeless vendor` followed by `cmakeless build --offline` (zero-network build from the vendored copy). |
| [12_cmake_globals](12_cmake_globals/) | Query any CMake variable: `project.cmake_globals()` runs a throwaway CMake configure immediately and hands back every variable it defined, so `if hasattr(cmake, "WIN32"): ...` (mirroring CMake's `if(DEFINED WIN32)`, not `if(WIN32)`) can steer `app.define(...)` before a single line of CMake is emitted. |
| [13_cxx_modules](13_cxx_modules/) | C++20 modules: a library whose entire interface is module interface units, declared with `modules=[...]` and emitted as a `target_sources(... FILE_SET CXX_MODULES ...)` block, imported by name from the executable with no header and no include directory anywhere. Because the project declares modules, its generated `CMakeLists.txt` asks for CMake 3.28 instead of the usual 3.25; projects that declare none are unaffected. `cmakeless doctor` reports whether the local CMake and generator can build it. |
| [14_mixed_languages](14_mixed_languages/) | C and C++ in one project: the `.c` file is detected from its suffix so `project()` enables C, `c_std=11` applies only to the target that compiles C, `warnings="max"` with `warnings_as_errors`, and typed links (`System.threads()`, `System.library("m")` guarded by `When.platform("linux")`) instead of raw CMake. |
| [15_profiles](15_profiles/) | Industry profiles: the project is `Profile.hardened() \| Profile.reproducible()`, the pricing engine swaps in `Profile.low_latency()`, a `Cpu.x86_64(level="v2")` target chosen in plain Python so ARM machines never see an x86 flag, and a linker map file via `map_file = True`. Every flag is visible in the generated file and in `cmakeless explain pricer`. |
| [16_shipping](16_shipping/) | Shipping a product: an ABI-versioned shared library (`version=`, `soversion=`, hidden visibility), install components, relative RPATH, bundled runtime DLLs (`runtime_dependencies=True`), `install_files()`, a pkg-config export, CPack metadata with a license, and a labeled test with a timeout. |
| [17_workspace](17_workspace/) | A monorepo: `cmakelessworkspace.py` lists two projects that share one `cmakeless.lock`; `cmakeless build --project editor` builds one and `--affected-since origin/main` builds only what changed. |
| [18_quality](18_quality/) | Quality verbs: a labeled test for `cmakeless test --label unit --junit report.xml`, a libFuzzer target for `cmakeless fuzz` (left out of the default build), an asset-cooking step via `add_assets()`, and `Rules.cert() \| Rules.modern()` clang-tidy checks when clang-tidy is installed, ready for `cmakeless lint --report sarif`, `coverage`, `profile`, and `evidence`. |
| [19_conan_recipe](19_conan_recipe/) | A Conan 2 recipe as the only project file: `conanfile.py` lists `requires = "fmt/11.2.0"`, and its `generate()` calls `project_from_conanfile(self)`, so `app.depends("fmt")` takes the version and CMake names from the Conan graph. cmakeless writes a plain `find_package()` `CMakeLists.txt` and no `cmakeless.lock`; Conan's own `CMake` helper configures and builds it. |
| [20_build_tests](20_build_tests/) | A build description with unit tests: `pytest tests` loads `cmakelessfile.py` with `load_project()` (no CMake, no compiler), asserts links and a hardening policy on every target, and compares the generated CMake with the reviewed snapshot in `tests/snapshots/` through the `cmake_snapshot` fixture. |

The generated `CMakeLists.txt` files are not committed: run any example once
and read the output. It should look like an expert wrote it by hand; if it
does not, that is a bug we want to hear about.
