"""Installs a git pre-commit hook, so problems surface before review."""

from __future__ import annotations

import subprocess
from pathlib import Path

from cmakeless.errors import ConfigurationError

HOOK_SCRIPT = """\
#!/bin/sh
# Installed by 'cmakeless hook'. Skip it once with 'git commit --no-verify'.
exec cmakeless check --fast
"""

_EXECUTABLE = 0o755


def install_hook(directory: Path) -> Path:
    """Write the pre-commit hook of the repository holding a directory.

    Args:
        directory: Any directory inside the repository.

    Returns:
        The hook's path.

    Raises:
        ConfigurationError: Outside a git repository, or when a different
            hook is already installed.
    """
    # Asking git honours core.hooksPath, worktrees, and submodules.
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--git-path", "hooks"],
            capture_output=True,
            text=True,
            check=False,
            cwd=directory,
        )
    except FileNotFoundError:
        raise ConfigurationError("'cmakeless hook' needs git, which is not on PATH.") from None
    if completed.returncode != 0:
        raise ConfigurationError(f"{directory} is not in a git repository. Run 'git init' first.")
    hook = (directory / completed.stdout.strip() / "pre-commit").resolve()
    if hook.exists() and hook.read_text(encoding="utf-8", errors="replace") != HOOK_SCRIPT:
        raise ConfigurationError(
            f"{hook} already exists. Add this line to it instead: cmakeless check --fast"
        )
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(HOOK_SCRIPT, encoding="utf-8", newline="\n")
    hook.chmod(_EXECUTABLE)
    return hook
