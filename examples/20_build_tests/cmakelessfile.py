"""A build description with unit tests of its own: run 'pytest tests' here.

The tests load this file without configuring or compiling anything, assert
on its targets, and compare the generated CMake with the reviewed snapshot in
tests/snapshots/. 'python cmakelessfile.py' still builds it as usual.
"""

from cmakeless import Profile, Project

project = Project(
    "shapes", version="1.0.0", cpp_std=20, warnings="strict", profile=Profile.hardened()
)

geometry = project.add_library("geometry", sources=["src/area.cpp"], public_headers="include/")

app = project.add_executable("shapes", sources=["src/main.cpp"])
app.link(geometry)

checks = project.add_test("geometry_checks", sources=["tests/area_test.cpp"], framework="none")
checks.link(geometry)

project.build()
