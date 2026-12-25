"""Safety as a switch: one argument turns the whole toolchain on.

There is no .clang-format, .clang-tidy, Doxyfile, or script in this folder.
Try 'cmakeless check', 'cmakeless check --fix', 'cmakeless docs --open',
'cmakeless perf ring_demo', and 'cmakeless doctor' for whatever is missing.
"""

from cmakeless import Profile, Project, Quality

project = Project(
    "ring",
    version="1.0.0",
    cpp_std=20,
    warnings="strict",
    profile=Profile.hardened(),
    quality=Quality(spelling=True, threads=True, fuzz_seconds=10, docs=True),
)

ring = project.add_library("ring", sources=["src/ring_buffer.cpp"], public_headers="include/")

demo = project.add_executable("ring_demo", sources=["src/main.cpp"])
demo.link(ring)

tests = project.add_test("ring_tests", sources=["tests/*.cpp"], framework="none")
tests.link(ring)

fuzz = project.add_fuzz_target("fuzz_ring", sources=["fuzz/fuzz_ring.cpp"])
fuzz.link(ring)

project.build()
