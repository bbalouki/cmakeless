"""Tools above the build description: importing, templates, git hooks, and skills.

This package re-exports every public name from its submodules, so
`from cmakeless.tools import ...` reaches the whole surface.
"""

from cmakeless.tools.hook import HOOK_SCRIPT, install_hook
from cmakeless.tools.importer import (
    IMPORT_BUILD_DIR,
    ImportResult,
    check_import,
    collapse_globs,
    compare_targets,
    import_project,
)
from cmakeless.tools.skill import (
    SKILL_DIRECTORIES,
    SKILL_FILE,
    SKILL_NAME,
    install_skill,
    skill_text,
)
from cmakeless.tools.templates import (
    TEMPLATES,
    available_templates,
    render_template,
    write_template,
)

__all__ = [
    "HOOK_SCRIPT",
    "IMPORT_BUILD_DIR",
    "SKILL_DIRECTORIES",
    "SKILL_FILE",
    "SKILL_NAME",
    "TEMPLATES",
    "ImportResult",
    "available_templates",
    "check_import",
    "collapse_globs",
    "compare_targets",
    "import_project",
    "install_hook",
    "install_skill",
    "render_template",
    "skill_text",
    "write_template",
]
