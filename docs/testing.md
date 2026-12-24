# Testing build descriptions

Build scripts are code, yet they are almost never tested: a broken flag or a
missing link edge is found by a failed build, or worse, by a binary that
ships without the hardening everyone assumed it had. A cmakeless description
is Python, so it can be unit tested like any other Python code. The tests run
in milliseconds and need no compiler, no CMake, and no network.

## Loading a description

`load_project()` runs a `cmakelessfile.py` the way a parent project loads a
subproject: `project.build()` only registers the project. Nothing is
configured, compiled, downloaded, or written to disk.

```python
from pathlib import Path

from cmakeless import load_project

DESCRIPTION = Path(__file__).resolve().parents[1] / "cmakelessfile.py"


def test_the_app_links_the_engine() -> None:
    project = load_project(DESCRIPTION)
    app = project.target("app")
    assert app.kind == "executable"
    assert app.links_to("engine")
    assert app.links_to("fmt::fmt")
```

`load_project()` returns a `ProjectView`:

| Member | What it gives you |
|---|---|
| `name`, `version` | The project name and version |
| `target_names` | Every target, tests and Python modules included |
| `target(name)` | A `TargetView`, or `LookupError` listing the real names |
| `dependencies` | Package name to version across the whole tree |
| `subproject(path)` | The view of a mounted subproject |
| `cmake()` | Every generated file as text, keyed by relative path |
| `model`, `project` | The frozen model and the original `Project`, for anything else |

A `TargetView` has `kind` (`"executable"`, `"static library"`, `"test"`,
`"python module"`, `"fuzz target"`, ...), `sources`, `links`, `defines`,
`links_to(name)`, `cmake()` (exactly the CMake this target contributes), and
`model`.

## Policy tests

Because each target's CMake is available as text, team rules become tests:

```python
def test_every_target_is_hardened() -> None:
    project = load_project(DESCRIPTION)
    for name in project.target_names:
        cmake = project.target(name).cmake()
        assert "/guard:cf" in cmake, f"{name} lacks MSVC control-flow guard"
        assert "-fstack-protector-strong" in cmake, f"{name} lacks the stack protector"
```

## Snapshot tests

A snapshot records the generated CMake in the repository, so every change to
it shows up in code review as a diff. Installing cmakeless registers a
pytest plugin that provides the `cmake_snapshot` fixture:

```python
def test_the_generated_cmake_matches_the_snapshot(cmake_snapshot) -> None:
    cmake_snapshot()
```

- With no argument the fixture uses the nearest `cmakelessfile.py` at or
  above the test file. Pass a path relative to the test file to choose one,
  and `name=` to choose the snapshot directory's name.
- The snapshot lives in `snapshots/<test name>/` next to the test file, with
  one file per generated file, named after it with a `.snapshot` suffix
  (`CMakeLists.txt.snapshot`). The suffix keeps snapshots out of the reach of
  `.gitignore` rules that ignore generated `CMakeLists.txt` files.
- The first run fails, because nothing is recorded yet. Record with
  `pytest --update-cmake-snapshots`, review the files, and commit them. A
  test never passes just because no snapshot exists.
- When the generated CMake changes, the test fails with a unified diff.
  Rerun with `--update-cmake-snapshots` if the change is intended.
- The cmakeless version in the header comment is replaced with `<version>`,
  so upgrading cmakeless alone does not invalidate snapshots.

Outside pytest, call `assert_cmake_snapshot(project, directory, update=False)`
directly.

## Dependencies in tests

`cmake()` and snapshots resolve dependencies offline, from `cmakeless.lock`
or a pin the registry already knows, and never rewrite the lockfile. If a
package has no offline pin yet, run `cmakeless lock` once and commit the
lockfile. Projects using `package_manager = "provided"` or
`project_from_conanfile()` need no pins at all.

## Scaffolded for you

Every `cmakeless init` template creates `tests/test_build_description.py`
with a first passing test and a commented-out snapshot test, and its CI
workflow runs it before the build. See
[example 20](https://github.com/bbalouki/cmakeless/tree/main/examples/20_build_tests)
for a complete project with policy and snapshot tests.
