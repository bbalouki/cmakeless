"""One file for the whole project: Conan resolves the packages, cmakeless writes the CMake.

Run it with 'conan build . --build=missing' from this directory. Conan installs
fmt, generate() writes CMakeLists.txt, and Conan's CMake helper builds it.
"""

from conan import ConanFile
from conan.tools.cmake import CMake, cmake_layout


class GreeterRecipe(ConanFile):
    """A small application whose CMake comes from the description in generate()."""

    name = "greeter"
    version = "1.0.0"
    settings = "os", "arch", "compiler", "build_type"
    requires = "fmt/11.2.0"
    generators = "CMakeDeps", "CMakeToolchain"
    exports_sources = "src/*"

    def layout(self) -> None:
        """Use Conan's standard build and generators folders."""
        cmake_layout(self)

    def generate(self) -> None:
        """Describe the targets; versions and CMake names come from the Conan graph."""
        # Imported here so consumers that download a prebuilt binary never
        # need cmakeless installed: Conan only calls generate() when building.
        from cmakeless import project_from_conanfile

        project = project_from_conanfile(self, warnings="strict")
        app = project.add_executable("greeter", sources=["src/main.cpp"])
        app.depends("fmt")
        project.generate()

    def build(self) -> None:
        """Configure and build with the CMake files Conan and cmakeless wrote."""
        cmake = CMake(self)
        cmake.configure()
        cmake.build()
