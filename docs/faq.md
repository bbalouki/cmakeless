# Frequently Asked Questions

Questions people ask when they first meet cmakeless, and the reasoning
behind each answer. Read this before proposing a change in direction: most
of these were weighed carefully, and the reasons still hold.

## Is CMakeless still a CMake generator?

Yes, and that is now one part of it. The build was the first problem worth
solving, and generating CMake is still how it is solved. The same description
already names every target, dependency, and platform, which is what the other
C++ tools need to be told, so CMakeless sets those up and runs them too. See
[The C++ toolchain](toolchain.md).

Nothing about the build changed: the generated CMake is still standalone, and
the checks never appear in it.

## Should C++ projects be rewritten in Rust to be safe?

That is a reasonable choice for some projects, and not one this tool argues
with. For the enormous amount of C++ that exists and works, there is a cheaper
first step: turn on the tools that already find most memory, threading, and
undefined-behavior bugs. They are not a proof, since sanitizers only see code
that runs, but most projects have never used them, and what stopped them was
setup.

## Isn't Python, then CMake, then Ninja overkill?

The chain looks long, but each step does a different job, and the Python step
is the cheapest one.

- **Python runs only when the description changes.** Loading a description
  and generating its CMake takes about 10-15 ms on a laptop (measured on the
  shipped examples), and importing cmakeless adds about a third of a second.
  Compiling a single translation unit usually takes longer than both.
- **The output needs no Python.** The generated `CMakeLists.txt` is plain,
  standalone CMake. IDEs, Conan, vcpkg, packagers, and anyone who clones the
  repository see an ordinary CMake project. Teams that want Python-free
  builds commit the generated files and run `cmakeless diff --exit-code` in
  CI, which fails when the committed CMake no longer matches the description.
- **CMake then Ninja is what every CMake project already has.** cmakeless adds
  one step in front of it. In return you get validation before CMake ever
  runs, correct flags for each compiler family, pinned dependencies with an
  SBOM, and build descriptions you can unit test.

## Why not write the build configuration in C++?

People who write C++ all day reasonably ask why the build is described in
another language. We considered it and chose Python, for these reasons:

1. **It has to be compiled before it can run.** A C++ build description
   needs a working compiler, standard library, and flags before it can do
   anything, and choosing the compiler, standard library, and flags is the
   build description's job. Cross-compiling makes this worse: the
   description must be compiled for the machine running the build, while the
   project targets a different device, so two toolchains are involved before
   the first line of your code is built. Python runs straight away on any
   machine that has it.
2. **Every change adds a compile step.** Editing a C++ description means
   compile, run, generate, configure. A Python description goes straight to
   generating, in milliseconds.
3. **The language is not where the difficulty lives.** The value is in
   knowing which flags each compiler needs, how each linker family spells
   its options, which CMake policies apply, and how packages are pinned.
   That knowledge would be the same in any language, and the generated CMake
   would be identical.
4. **The integrations are Python.** Conan recipes are Python, so a Python
   description can live inside `conanfile.py` (see
   [Conan recipes](conan.md)). Plugins install with pip and register through
   entry points. A C++ front end would need its own packaging and could not
   run inside a recipe.
5. **The real complaint, untested build scripts, is solved in Python.**
   Build descriptions load without a compiler or CMake, so pytest can check
   their targets, flags, and generated CMake in milliseconds (see
   [Testing build descriptions](testing.md)). Testing a C++ description would
   mean compiling it first.
6. **Python is rarely an extra dependency.** C++ toolchains already depend on
   it: Meson, Conan, and SCons are written in Python, and so are many
   compiler and analysis helper scripts. And as noted above, people who only
   build the generated CMake do not need Python at all.

Because the API layer freezes every description into a language-neutral
model before anything is emitted, a different front end (a declarative file,
for example) could produce the same model later without changing the
emitter. A C++ front end is not planned.

## Does using cmakeless from Conan make cmakeless depend on Conan?

No. cmakeless works in three ways, and only the third involves Conan
driving the build:

| Mode | Who is in charge | Conan needed? |
|---|---|---|
| Standalone (the default) | cmakeless fetches packages, configures, builds, tests, and packages | No |
| cmakeless runs Conan (`project.package_manager = "conan"`) | cmakeless writes `conanfile.txt` and runs `conan install` | Only for projects that choose it |
| Conan runs cmakeless (`project_from_conanfile()`) | Conan owns packages and the build; cmakeless writes `CMakeLists.txt` | Yes, the project already uses Conan |

The Conan helper never imports Conan: it reads a few attributes of the recipe
object Conan passes in. cmakeless keeps a single runtime dependency, and its
test suite runs on machines without Conan installed.

## Why does `depends()` need a version?

Outside a package manager, cmakeless resolves and pins the package itself,
so the version is the one fact it cannot guess. When a tool driving
cmakeless already chose the version (a Conan recipe, a prepared container
image), declare it once with `project.dependencies.provide()`, or let
`project_from_conanfile()` do it. From then on `depends("fmt")` takes the
provided version.
