# The C++ Toolchain

C++ can be written safely. The compilers, sanitizers, and analyzers that catch
most memory, threading, and undefined-behavior bugs already exist and are free.
What stops teams using them is the setup: each one has its own config file,
flags, platform quirks, and script to run it.

CMakeless does that setup. You choose what you want in `cmakelessfile.py`, and
one command runs it.

## Turn it on

```python
from cmakeless import Project, Quality

project = Project("myapp", cpp_std=20, quality=Quality())
```

```bash
$ cmakeless check
[cmakeless] check
  format     ok       every file is formatted
  tidy       FAIL     1 finding(s); 'cmakeless check --fix' repairs what it can
  cppcheck   ok       clean
  tests      FAIL     runtime error: signed integer overflow: 2147483647 + 3 cannot be represented in type 'int'; see build/sanitize-address-undefined/cmakeless-log.txt
```

There is no `.clang-format`, `.clang-tidy`, or `Doxyfile` to write. If the
project has its own, CMakeless uses it. `cmakeless check` also works without a
`quality=` argument, with the defaults below.

## Choose the checks

Every check is one argument of `Quality`:

| Argument       | Default                    | What it does                                                         | Tool            |
| -------------- | -------------------------- | -------------------------------------------------------------------- | --------------- |
| `format`       | `True`                     | Requires one layout; a style name such as `"google"` selects another | clang-format    |
| `tidy`         | `True`                     | Finds bugs and outdated code; a `Rules` set selects the checks       | clang-tidy      |
| `cppcheck`     | `True`                     | Analyzes the code a second, independent way                          | cppcheck        |
| `spelling`     | `False`                    | Finds misspelled words in code and Markdown                          | codespell       |
| `sanitize`     | `["address", "undefined"]` | Runs the tests under these sanitizers                                | the compiler    |
| `threads`      | `False`                    | Runs the tests again to find data races                              | ThreadSanitizer |
| `memcheck`     | `False`                    | Runs the tests again to find leaks and uninitialized reads           | Valgrind        |
| `fuzz_seconds` | `0`                        | Runs every fuzz target for this long                                 | libFuzzer       |
| `min_coverage` | `None`                     | Fails below this line coverage percentage                            | gcovr           |
| `docs`         | `False`                    | Fails on broken documentation comments                               | Doxygen         |
| `exclude`      | `()`                       | Leaves files, directories, or globs out of source checks             |                 |

`Quality.strict()` turns everything on:

```python
quality = Quality.strict(min_coverage=80, exclude=["legacy/"])
```

`build/`, `vendor/`, `third_party/`, `external/`, and hidden directories are
never checked: they are not your code.

### Which layout clang-format enforces

A project's own `.clang-format` always wins, and `Quality(format="google")` picks
a style clang-format knows by name. Otherwise the built-in style applies: Google's,
with four-space indentation, 100 columns, aligned declarations and assignments, a
space before a braced list (`int value {0};`), and one parameter per line when they
do not fit on one. `cmakeless init` writes the same style to a `.clang-format`, so
editors agree with the check.

### Which clang-tidy checks run

The first of these that applies:

1. `project.lint(clang_tidy=...)`, which also runs clang-tidy during the build.
2. `Quality(tidy=Rules.core_guidelines())`, or any other `Rules` set.
3. The project's own `.clang-tidy`.
4. `Rules.recommended()`: checks that find bugs, without the opinionated ones.

## One gate, everywhere

| Where              | Command                         | Behavior                                               |
| ------------------ | ------------------------------- | ------------------------------------------------------ |
| At your desk       | `cmakeless check`               | Runs everything; says what was `skipped`, and why      |
| To repair          | `cmakeless check --fix`         | Applies clang-tidy and clang-format fixes, then checks |
| Before each commit | `cmakeless hook`                | Installs a git hook that runs `cmakeless check --fast` |
| In CI              | `cmakeless check --strict`      | Also fails when a check was skipped                    |
| For other programs | `cmakeless check -o check.json` | Writes the summary as JSON                             |

### What `skipped` means

A check that could not run, or had nothing to check, is never shown as `ok`:

| Reason                                              | What to do                                          |
| --------------------------------------------------- | --------------------------------------------------- |
| The tool is not installed                           | Run `cmakeless doctor`                              |
| No test is declared                                 | Add one with `project.add_test()`                   |
| Every test is empty, disabled, or skipped           | Write or enable one                                 |
| Fuzzing is on, but no fuzz target is declared       | Add one with `project.add_fuzz_target()`            |
| There is no source to read, or `exclude` covers all | Narrow `exclude`, or turn that check off            |
| The compiler has no ThreadSanitizer or libFuzzer    | Use another compiler, or another platform           |

This matters most for sanitizers, which only see code that runs: a program with
no tests can hold any bug and still build cleanly. `--strict` turns every
`skipped` into a failure, so use it in CI.

When the compiler supports some of the requested sanitizers, or none, the tests
still run and count, and the `tests` line names each one that was missing.

New projects start with this wired in: `cmakeless init` writes `quality=Quality()`
and a CI workflow that runs the strict gate.

## The verbs on their own

```bash
$ cmakeless format                 # rewrite every source and header
$ cmakeless format --check         # report only; exits 1 when something would change
$ cmakeless lint --fix             # clang-tidy, applying the fixes it offers
$ cmakeless lint --report sarif -o lint.sarif   # clang-tidy and cppcheck, for GitHub code scanning
$ cmakeless test --sanitize=thread
$ cmakeless coverage               # HTML and Cobertura reports
$ cmakeless fuzz fuzz_parse --time 60
$ cmakeless docs --open            # API reference from your comments
$ cmakeless perf myapp -- --size 1000   # where the program spends its time
$ cmakeless profile                # where the build spends its time
```

### Documentation

`cmakeless docs` runs Doxygen over the project, with `README.md` as the front
page, and writes `build/docs/html/index.html`. Diagrams appear when Graphviz is
installed. To refine it:

```python
project.docs(
    inputs=["include"],
    require_documentation=True,
    settings={"HTML_COLORSTYLE": "DARK"},
)
```

A `Doxyfile` at the project root is honored too. `settings` wins over it.

### Runtime profiling

`cmakeless perf` builds the executable optimized and with symbols, in a tree of
its own, and runs it under the first profiler installed:
[samply](https://github.com/mstange/samply) (Linux, macOS, and Windows), `perf`,
or Valgrind's callgrind. Choose one with `--tool`.

Sampling needs permission from the system. On Linux, samply and `perf` need
`sudo sysctl kernel.perf_event_paranoid=1`. On Windows, samply records through
`xperf`, part of Microsoft's Windows Performance Toolkit, and asks for
administrator approval. Callgrind needs neither, but runs many times slower.

### Fuzzing

`cmakeless fuzz` instruments the whole project, not only the fuzz target, so the
fuzzer can see new paths inside your libraries and the sanitizers can see the
bugs on them. It needs LLVM's Clang or MSVC.

## What to install

`cmakeless doctor` lists every tool CMakeless can drive, whether it is
installed, what it unlocks, and the command that installs it on this machine:

```bash
$ cmakeless doctor
  code quality
    clang-tidy           ok      found at /usr/bin/clang-tidy
    cppcheck             missing not found on PATH
                                 unlocks: a second static analyzer in 'cmakeless lint' and 'cmakeless check'
                                 install: sudo apt install cppcheck
```

Only CMake is required. The checkers that ship as Python packages install
together:

```bash
$ pip install "cmakeless[tools]"
```

That brings clang-format, clang-tidy, codespell, gcovr, and Ninja. CMakeless
never installs anything by itself. `cmakeless doctor --json` gives scripts the
same information.

### Platform support

|                            | Linux | macOS                     | Windows        |
| -------------------------- | ----- | ------------------------- | -------------- |
| AddressSanitizer           | yes   | yes                       | yes            |
| UndefinedBehaviorSanitizer | yes   | yes                       | `clang++` only |
| ThreadSanitizer            | yes   | yes                       | no             |
| Valgrind                   | yes   | no                        | no             |
| Fuzzing                    | Clang | LLVM's Clang, not Apple's | MSVC and Clang |
| Coverage                   | yes   | yes                       | Clang only     |

A sanitized Python extension cannot be loaded by an ordinary Python, so
projects with a Python module run their tests without sanitizers.

## What we left out, and why

- **MemorySanitizer.** Every library in the program, the C++ standard library
  included, must be rebuilt with it, or it reports errors that are not there.
  `memcheck=True` finds the same uninitialized reads without that.
- **include-what-you-use in the gate.** Its advice needs review and often needs
  mapping files. It stays available as `project.lint(iwyu=True)`.
- **Commercial analyzers.** Their licenses rule out a default. A tool that reads
  `compile_commands.json`, which CMakeless always writes with Ninja, works
  alongside it.

These tools catch most of the bugs they are designed for, in the code your tests
and fuzzers reach. They do not prove that a program is correct.

## Coding assistants

CMakeless ships a skill that teaches a coding assistant to set up and check C++
projects with it:

```bash
$ cmakeless skill                  # .agents/skills/, read by several assistants
$ cmakeless skill --agent claude   # .claude/skills/
$ cmakeless skill --user           # for every project, in your home directory
$ cmakeless skill --directory DIR  # anywhere else
```

The skill covers the common path and links to this documentation, the examples,
and the source for the rest. Run the command again after upgrading CMakeless to
refresh it.
