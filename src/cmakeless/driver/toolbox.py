"""The catalogue of C++ tools cmakeless drives: what each unlocks, how to get it."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from cmakeless.errors import ToolchainError

PLATFORMS: tuple[str, ...] = ("linux", "macos", "windows")

# The checkers that ship as Python wheels, installable next to cmakeless.
TOOLS_EXTRA = 'pip install "cmakeless[tools]"'


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """One external tool cmakeless can drive.

    Attributes:
        name: The name shown to the user.
        group: The purpose it serves, used as a report heading.
        unlocks: What works once it is installed.
        install: Install command by platform ("linux", "macos", "windows").
            A platform the tool does not support has no entry.
        executables: Program names to look for; empty means the name itself.
    """

    name: str
    group: str
    unlocks: str
    install: Mapping[str, str] = field(default_factory=dict)
    executables: tuple[str, ...] = ()

    def find(self) -> str | None:
        """Locate the tool on PATH.

        Returns:
            The path of the first executable found, or None.
        """
        candidates = self.executables or (self.name,)
        return next((path for name in candidates if (path := shutil.which(name))), None)

    def install_supported(self) -> bool:
        """Tell whether the tool exists for this machine's platform.

        Returns:
            True when there is a way to install it here.
        """
        return current_platform() in self.install

    def install_hint(self, platform: str | None = None) -> str:
        """Tell how to install the tool.

        Args:
            platform: A PLATFORMS member, or None for this machine.

        Returns:
            The command to run, or a note that the platform is unsupported.
        """
        where = platform or current_platform()
        return self.install.get(where, f"not available on {where}")


def _everywhere(command: str) -> dict[str, str]:
    """Use one install command on every platform.

    Args:
        command: The command.

    Returns:
        The command by platform.
    """
    return dict.fromkeys(PLATFORMS, command)


def _native(linux: str, macos: str, windows: str | None = None) -> dict[str, str]:
    """Build install commands from each platform's package name.

    Args:
        linux: The apt package.
        macos: The Homebrew formula.
        windows: The winget package id, or None when there is none.

    Returns:
        The commands by platform.
    """
    commands = {"linux": f"sudo apt install {linux}", "macos": f"brew install {macos}"}
    if windows is not None:
        commands["windows"] = f"winget install {windows}"
    return commands


_COMPILER_INSTALL = {
    "linux": "sudo apt install build-essential",
    "macos": "xcode-select --install",
    "windows": 'install Visual Studio Build Tools with "Desktop development with C++"',
}

# The prebuilt installers samply publishes, so profiling needs no Rust toolchain.
_SAMPLY_RELEASE = "https://github.com/mstange/samply/releases/download/samply-v0.13.1"
_SAMPLY_SHELL = f"curl -LsSf {_SAMPLY_RELEASE}/samply-installer.sh | sh"
_SAMPLY_INSTALL = {
    "linux": _SAMPLY_SHELL,
    "macos": _SAMPLY_SHELL,
    "windows": (
        f'powershell -ExecutionPolicy Bypass -c "irm {_SAMPLY_RELEASE}/samply-installer.ps1 | iex"'
        " (it also needs xperf, from the Windows Performance Toolkit)"
    ),
}

_CATALOGUE: tuple[ToolSpec, ...] = (
    ToolSpec(
        "ninja",
        "build",
        "fast builds, C++20 modules, and the compile database clang-tidy reads",
        _everywhere("pip install ninja"),
    ),
    ToolSpec("ccache", "build", "faster rebuilds", _native("ccache", "ccache", "Ccache.Ccache")),
    ToolSpec(
        "sccache", "build", "shared caches in CI", _native("sccache", "sccache", "Mozilla.sccache")
    ),
    ToolSpec(
        "clang-format",
        "code quality",
        "'cmakeless format' and the format check",
        _everywhere(TOOLS_EXTRA),
    ),
    ToolSpec(
        "clang-tidy",
        "code quality",
        "'cmakeless lint' and the tidy check",
        _everywhere(TOOLS_EXTRA),
    ),
    ToolSpec(
        "cppcheck",
        "code quality",
        "a second static analyzer in 'cmakeless lint' and 'cmakeless check'",
        _native("cppcheck", "cppcheck", "Cppcheck.Cppcheck"),
    ),
    ToolSpec(
        "include-what-you-use",
        "code quality",
        "project.lint(iwyu=True), which finds unused includes",
        _native("iwyu", "include-what-you-use"),
        ("include-what-you-use", "iwyu"),
    ),
    ToolSpec(
        "codespell", "code quality", "the spelling check in Quality()", _everywhere(TOOLS_EXTRA)
    ),
    ToolSpec(
        "gcovr",
        "testing",
        "'cmakeless coverage' reports and Quality(min_coverage=...)",
        _everywhere(TOOLS_EXTRA),
    ),
    ToolSpec(
        "valgrind",
        "testing",
        "Quality(memcheck=True): leaks and uninitialized reads",
        {"linux": "sudo apt install valgrind"},
    ),
    ToolSpec(
        "llvm-profdata",
        "performance",
        "'cmakeless pgo' with Clang",
        _native("llvm", "llvm", "LLVM.LLVM"),
    ),
    ToolSpec(
        "samply",
        "performance",
        "'cmakeless perf': a flame graph in your browser",
        _SAMPLY_INSTALL,
    ),
    ToolSpec(
        "perf",
        "performance",
        "'cmakeless perf' through the Linux kernel profiler",
        {"linux": "sudo apt install linux-tools-generic"},
    ),
    ToolSpec(
        "doxygen",
        "documentation",
        "'cmakeless docs': API reference from your comments",
        _native("doxygen", "doxygen", "DimitriVanHeesch.Doxygen"),
    ),
    ToolSpec(
        "graphviz",
        "documentation",
        "class and call diagrams in 'cmakeless docs'",
        _native("graphviz", "graphviz", "Graphviz.Graphviz"),
        ("dot",),
    ),
    ToolSpec(
        "vcpkg",
        "dependencies",
        'project.package_manager = "vcpkg"',
        _everywhere("git clone https://github.com/microsoft/vcpkg, then run its bootstrap script"),
    ),
    ToolSpec(
        "conan",
        "dependencies",
        'project.package_manager = "conan"',
        _everywhere("pip install conan"),
    ),
)

COMPILER = ToolSpec(
    "compiler",
    "build",
    "everything that compiles",
    _COMPILER_INSTALL,
    ("c++", "g++", "clang++", "cl", "clang-cl"),
)

TOOLBOX: Mapping[str, ToolSpec] = {spec.name: spec for spec in _CATALOGUE}


def current_platform() -> str:
    """Name this machine's platform the way the catalogue does.

    Returns:
        "windows", "macos", or "linux" (used for every other Unix).
    """
    return {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")


def expose_bundled_tools() -> None:
    """Let tools installed in cmakeless's own environment be found.

    pipx and 'uv tool install' put only the cmakeless command on PATH, so the
    wheels installed beside it would stay invisible. They are appended last:
    a tool the user put on PATH always wins.
    """
    _append_to_path(Path(sys.executable).parent)


def expose_sanitizer_runtime(system_name: str, compiler: str) -> None:
    """Let programs built with Clang's sanitizers start on Windows.

    Clang keeps the AddressSanitizer DLL in its own resource directory, which
    is on nobody's PATH, so a sanitized program would die before main().

    Args:
        system_name: The system CMake builds for; only "Windows" needs this.
        compiler: The C++ compiler's path.
    """
    if system_name != "Windows" or not Path(compiler).stem.lower().startswith("clang"):
        return
    completed = subprocess.run(
        [compiler, "-print-resource-dir"], capture_output=True, text=True, check=False
    )
    runtime = Path(completed.stdout.strip()) / "lib" / "windows"
    if completed.returncode == 0 and runtime.is_dir():
        _append_to_path(runtime)


def find_llvm_tool(name: str, compiler: str) -> str:
    """Locate an LLVM helper that matches the Clang that built the project.

    Debian and Ubuntu link only the compiler into PATH and leave its helpers in
    a versioned directory; Apple reaches them through xcrun.

    Args:
        name: The helper, for example "llvm-cov".
        compiler: The C++ compiler's path, or "" when unknown.

    Returns:
        The helper's path.

    Raises:
        ToolchainError: When it is nowhere to be found.
    """
    beside = shutil.which(name, path=str(Path(compiler).resolve().parent)) if compiler else None
    found = beside or shutil.which(name)
    if found is None and (xcrun := shutil.which("xcrun")) is not None:
        completed = subprocess.run(
            [xcrun, "--find", name], capture_output=True, text=True, check=False
        )
        found = completed.stdout.strip() if completed.returncode == 0 else None
    if not found:
        raise ToolchainError(
            f"'{name}' is neither beside the compiler nor on PATH. It ships with LLVM: "
            f"{TOOLBOX['llvm-profdata'].install_hint()}"
        )
    return found


def _append_to_path(directory: Path) -> None:
    """Add a directory to the end of this process's PATH, once.

    Args:
        directory: The directory; whatever is already on PATH wins over it.
    """
    entries = os.environ.get("PATH", "").split(os.pathsep)
    if str(directory) not in entries:
        os.environ["PATH"] = os.pathsep.join([*filter(None, entries), str(directory)])
