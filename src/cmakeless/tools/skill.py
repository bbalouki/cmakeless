"""Installs the agent skill that ships inside the package."""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path

from cmakeless.errors import ConfigurationError

SKILL_NAME = "cmakeless"
SKILL_FILE = "SKILL.md"

# Where coding assistants look for skills, relative to a project or home.
SKILL_DIRECTORIES: dict[str, Path] = {
    "agents": Path(".agents") / "skills",
    "claude": Path(".claude") / "skills",
}


def skill_text() -> str:
    """Read the skill that matches the installed version.

    Returns:
        The SKILL.md text.
    """
    source = files("cmakeless") / "skills" / SKILL_NAME / SKILL_FILE
    return source.read_text(encoding="utf-8")


def install_skill(base: Path, *, agent: str = "agents", directory: Path | None = None) -> Path:
    """Write the skill where a coding assistant will find it.

    Installing again replaces the file, which is how it is upgraded.

    Args:
        base: The project or home directory.
        agent: A SKILL_DIRECTORIES name.
        directory: A skills directory to use instead, or None.

    Returns:
        The installed file.

    Raises:
        ConfigurationError: When the agent name is unknown.
    """
    if directory is None and agent not in SKILL_DIRECTORIES:
        raise ConfigurationError(
            f"Unknown agent {agent!r}. Pick one of: {', '.join(SKILL_DIRECTORIES)}, "
            f"or name its skills directory with --directory."
        )
    parent = directory if directory is not None else SKILL_DIRECTORIES[agent]
    target = base / parent / SKILL_NAME / SKILL_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(skill_text(), encoding="utf-8", newline="\n")
    return target
