# Using cmakeless from a Conan recipe

Projects that already build with Conan 2 can keep `conanfile.py` as their
only project file. Conan keeps doing what it does: it resolves and installs
packages, generates the toolchain, and runs CMake. cmakeless does one thing:
inside the recipe's `generate()` method, it writes the `CMakeLists.txt` that
Conan's `CMake` helper then configures.

```text
conan build .
   ├── resolve and install packages (Conan)
   ├── generate()
   │     ├── CMakeDeps, CMakeToolchain (Conan)
   │     └── project_from_conanfile(self) ... project.generate() (cmakeless)
   └── build()
         └── CMake configure and build (Conan)
```

## The recipe

```python
from conan import ConanFile
from conan.tools.cmake import CMake, cmake_layout


class GreeterRecipe(ConanFile):
    name = "greeter"
    version = "1.0.0"
    settings = "os", "arch", "compiler", "build_type"
    requires = "fmt/11.2.0"
    generators = "CMakeDeps", "CMakeToolchain"
    exports_sources = "src/*"

    def layout(self):
        cmake_layout(self)

    def generate(self):
        from cmakeless import project_from_conanfile

        project = project_from_conanfile(self, warnings="strict")
        app = project.add_executable("greeter", sources=["src/main.cpp"])
        app.depends("fmt")
        project.generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()
```

Run it with `conan build . --build=missing`. The complete project is
[example 19](https://github.com/bbalouki/cmakeless/tree/main/examples/19_conan_recipe).

## What `project_from_conanfile()` does

- **Root, name, and version** come from the recipe: `self.source_folder`,
  `name`, and `version`. Pass `name=` or `version=` to override them; a
  consumer recipe without a `name` attribute must pass `name=`.
- **The C++ standard** follows the profile's `compiler.cppstd` (`gnu20` counts
  as 20), or 17 when the profile sets none. Pass `cpp_std=` to override it.
- **Every host package in the graph is declared** with
  `project.dependencies.provide()`, under the config-file and target names
  CMakeDeps generates: the recipe's `cmake_file_name` and `cmake_target_name`
  properties when set, otherwise the package name and `name::name`. Declaring
  a package does not link it: only targets that call `depends()` use it.
- **`depends("fmt")` takes the version from the graph**, so the version is
  written once, in `requires`. Asking for a different version, for example
  `depends("fmt/10.2.1")` when the graph holds 11.2.0, is an error.
- **The project uses the `"provided"` package manager.** The generated CMake
  contains plain `find_package(fmt 11.2.0 REQUIRED)` calls that CMakeDeps
  satisfies. cmakeless fetches nothing and writes no `cmakeless.lock`: Conan
  owns the pins (use `conan lock` for a lockfile).

Everything else is the ordinary cmakeless API: warning presets, profiles,
hardening, sanitizers, libraries, tests, and install rules all work the same.
Versions that CMake cannot compare, such as `cci.20240531`, are left out of
the `find_package()` call and checked by Conan instead.

## Installing cmakeless where Conan can import it

Conan imports the recipe with its own Python, so cmakeless must be installed
there: `pip install conan cmakeless` into the same environment. The standalone
Conan installers bundle their own Python, which does not see packages you
installed with pip, so install Conan with pip when you use this pattern.

Import cmakeless inside `generate()`, not at the top of the recipe. Conan
only calls `generate()` when it builds the package, so consumers that
download a prebuilt binary never need cmakeless installed.

## Using it without Conan

`project.dependencies.provide()` and `project.package_manager = "provided"`
are not tied to Conan. Any tool that installs packages before cmakeless
runs, such as a prepared container image or a monorepo bootstrap script, can
declare what it installed the same way:

```python
project.package_manager = "provided"
project.dependencies.provide("fmt", "11.2.0")
project.dependencies.provide("openssl", "3.4.1", cmake_name="OpenSSL", targets=["OpenSSL::SSL"])
app.depends("fmt")
```
