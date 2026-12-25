"""Environment diagnostics: what 'cmakeless doctor' checks on a new machine.

Every probe here is read-only: no project, no cmakelessfile.py, and no
CMakeLists.txt is required, so this can run on a brand-new checkout before
anything else has been set up.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from cmakeless._constants import CMAKE_MINIMUM_VERSION, CXX_MODULES_MINIMUM_VERSION
from cmakeless.driver.generators import select_generator, supports_cxx_modules
from cmakeless.driver.toolbox import COMPILER, TOOLBOX, ToolSpec, current_platform

_NETWORK_PROBE_URL = "https://github.com"
_NETWORK_TIMEOUT_SECONDS = 3.0
_TOOL_TIMEOUT_SECONDS = 10.0

_BUILD_GROUP = "build"
_NETWORK_GROUP = "dependencies"
_VSWHERE = Path("Microsoft Visual Studio") / "Installer" / "vswhere.exe"

_VERSION_PATTERN = re.compile(r"(\d+)\.(\d+)\.(\d+)")


@dataclass(frozen=True, slots=True)
class DoctorCheck:
    """One diagnostic result.

    Attributes:
        name: The tool or capability checked.
        ok: True when the check passed (for an optional tool, when it was
            found on PATH).
        required: True when a failing check should fail the whole verb's
            exit code.
        detail: A one-line human-readable result.
        group: The purpose the tool serves, used as a report heading.
        unlocks: What works once the tool is installed.
        install: The command that installs it on this machine.
    """

    name: str
    ok: bool
    required: bool
    detail: str
    group: str = _BUILD_GROUP
    unlocks: str = ""
    install: str = ""


def run_diagnostics() -> tuple[DoctorCheck, ...]:
    """Probe the current machine for everything a cmakeless build needs.

    Returns:
        One DoctorCheck per probe: cmake, a compiler, the auto-selected
        generator, module support, every optional tool, and network access.
    """
    checks = [_check_cmake(), _check_compiler(), _check_generator(), _check_cxx_modules()]
    checks.extend(
        _check_optional_tool(spec) for spec in TOOLBOX.values() if spec.install_supported()
    )
    checks.append(_check_network())
    return tuple(checks)


def _check_cxx_modules() -> DoctorCheck:
    """Check whether this machine could build a project that uses C++20 modules.

    Never required: most projects declare no module interfaces, and the ones
    that do already fail at freeze time with a more specific message.

    Returns:
        The DoctorCheck for C++20 module support, naming whichever of the
        CMake version or the generator falls short.
    """
    path = shutil.which("cmake")
    version = None if path is None else _tool_version(path)
    if version is None:
        return DoctorCheck(
            name="modules", ok=False, required=False, detail="cmake not usable; see above"
        )
    if _parse_version(version) < _parse_version(CXX_MODULES_MINIMUM_VERSION):
        detail = f"cmake {version} is older than the {CXX_MODULES_MINIMUM_VERSION} modules need"
        return DoctorCheck(name="modules", ok=False, required=False, detail=detail)
    generator = select_generator(None)
    if not supports_cxx_modules(generator):
        detail = (
            f"generator {generator.name!r} cannot scan for modules; "
            f'use "ninja", "ninja-multi", or "vs"'
        )
        return DoctorCheck(name="modules", ok=False, required=False, detail=detail)
    return DoctorCheck(
        name="modules", ok=True, required=False, detail=f"cmake {version} with {generator.name}"
    )


def _check_cmake() -> DoctorCheck:
    """Check that cmake is on PATH and meets the minimum version.

    Returns:
        The DoctorCheck for cmake.
    """
    path = shutil.which("cmake")
    if path is None:
        return DoctorCheck(
            name="cmake",
            ok=False,
            required=True,
            detail="not found on PATH; install CMake from https://cmake.org/download/",
            unlocks="every verb that configures, builds, or tests",
            install="pip install cmake",
        )
    version = _tool_version(path)
    if version is None:
        return DoctorCheck(
            name="cmake",
            ok=False,
            required=True,
            detail=f"found at {path}, but --version output could not be parsed",
        )
    ok = _parse_version(version) >= _parse_version(CMAKE_MINIMUM_VERSION)
    detail = (
        f"{version} (>= {CMAKE_MINIMUM_VERSION} required)"
        if ok
        else f"{version} is older than the required {CMAKE_MINIMUM_VERSION}"
    )
    return DoctorCheck(name="cmake", ok=ok, required=True, detail=detail)


def _check_generator() -> DoctorCheck:
    """Check which CMake generator cmakeless would auto-select.

    Returns:
        The DoctorCheck for the generator (always ok: auto-selection with
        no explicit name never raises).
    """
    generator = select_generator(None)
    return DoctorCheck(name="generator", ok=True, required=True, detail=generator.name)


def _check_compiler() -> DoctorCheck:
    """Check for a C++ compiler, on PATH or inside a Visual Studio install.

    Returns:
        The DoctorCheck for the compiler; optional, since a project that only
        cross-compiles brings its own.
    """
    found = COMPILER.find() or _visual_studio()
    if found is not None:
        return DoctorCheck(name="compiler", ok=True, required=False, detail=f"found at {found}")
    return _missing(COMPILER)


def _visual_studio() -> str | None:
    """Ask Visual Studio's own locator for an install that has the C++ tools.

    Returns:
        The install path, or None off Windows or when there is none.
    """
    base = os.environ.get("ProgramFiles(x86)")  # noqa: SIM112
    if current_platform() != "windows" or base is None or not (Path(base) / _VSWHERE).is_file():
        return None
    command = [str(Path(base) / _VSWHERE), "-latest", "-products", "*"]
    command += ["-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64"]
    command += ["-property", "installationPath"]
    completed = subprocess.run(
        command, capture_output=True, text=True, timeout=_TOOL_TIMEOUT_SECONDS, check=False
    )
    return completed.stdout.strip() or None


def _check_optional_tool(spec: ToolSpec) -> DoctorCheck:
    """Check whether an optional tool is on PATH.

    Args:
        spec: The tool to look for.

    Returns:
        The DoctorCheck for this tool; never required.
    """
    path = spec.find()
    if path is None:
        return _missing(spec)
    return DoctorCheck(
        name=spec.name,
        ok=True,
        required=False,
        detail=f"found at {path}",
        group=spec.group,
        unlocks=spec.unlocks,
    )


def _missing(spec: ToolSpec) -> DoctorCheck:
    """Report a tool that is not installed, and how to change that.

    Args:
        spec: The missing tool.

    Returns:
        The failing, optional DoctorCheck.
    """
    return DoctorCheck(
        name=spec.name,
        ok=False,
        required=False,
        detail="not found on PATH",
        group=spec.group,
        unlocks=spec.unlocks,
        install=spec.install_hint(),
    )


def _check_network() -> DoctorCheck:
    """Check whether a short-timeout HTTPS request succeeds.

    Returns:
        The DoctorCheck for network access; never required, since builds
        with a complete lockfile and vendored dependencies need none.
    """
    try:
        # nosec B310 - _NETWORK_PROBE_URL is a fixed https:// constant, never
        # user input, so the scheme is already known-safe here.
        with urllib.request.urlopen(  # nosec B310
            _NETWORK_PROBE_URL, timeout=_NETWORK_TIMEOUT_SECONDS
        ):
            pass
    except (urllib.error.URLError, OSError) as error:
        detail = f"could not reach {_NETWORK_PROBE_URL} ({error})"
        return DoctorCheck(
            name="network", ok=False, required=False, detail=detail, group=_NETWORK_GROUP
        )
    detail = f"reached {_NETWORK_PROBE_URL}"
    return DoctorCheck(name="network", ok=True, required=False, detail=detail, group=_NETWORK_GROUP)


def _tool_version(path: str) -> str | None:
    """Run '<path> --version' and extract a dotted version number.

    Args:
        path: The executable's absolute path.

    Returns:
        The first "X.Y.Z"-shaped token found in the output, or None.
    """
    completed = subprocess.run(
        [path, "--version"],
        capture_output=True,
        text=True,
        timeout=_TOOL_TIMEOUT_SECONDS,
        check=False,
    )
    match = _VERSION_PATTERN.search(completed.stdout or completed.stderr or "")
    return match.group(0) if match else None


def _parse_version(text: str) -> tuple[int, ...]:
    """Parse a dotted version string into a comparable tuple.

    Args:
        text: A "X.Y.Z"-shaped version string.

    Returns:
        The version as an (X, Y, Z) integer tuple.
    """
    return tuple(int(part) for part in text.split("."))
