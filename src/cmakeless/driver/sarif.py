"""Checker output to findings, and findings to SARIF 2.1.0 for code scanning."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"

_CLANG_TIDY = "clang-tidy"

_DIAGNOSTIC = re.compile(
    r"""
    ^(?P<file>.+?):(?P<line>\d+):(?P<column>\d+):\s+
    (?P<level>warning|error):\s+
    (?P<message>.*?)
    (?:\s+\[(?P<check>[\w.,-]+)\])?$
    """,
    re.VERBOSE | re.MULTILINE,
)


@dataclass(frozen=True, slots=True)
class Finding:
    """One static-analysis diagnostic.

    Attributes:
        file: The file as the tool printed it.
        line: 1-based line.
        column: 1-based column.
        level: "warning" or "error".
        message: The diagnostic text.
        check: The check that produced it, for example "bugprone-use-after-move".
        tool: The program that reported it.
    """

    file: str
    line: int
    column: int
    level: str
    message: str
    check: str
    tool: str = _CLANG_TIDY


def parse_clang_tidy(output: str) -> list[Finding]:
    """Extract every located diagnostic from clang-tidy's output.

    Args:
        output: clang-tidy's combined output.

    Returns:
        The findings, in output order, without duplicates (a header's
        diagnostic repeats for every translation unit that includes it).
    """
    findings: dict[tuple[str, int, int, str], Finding] = {}
    for match in _DIAGNOSTIC.finditer(output):
        finding = Finding(
            file=match["file"],
            line=int(match["line"]),
            column=int(match["column"]),
            level=match["level"],
            message=match["message"],
            check=match["check"] or "clang-diagnostic",
        )
        findings.setdefault((finding.file, finding.line, finding.column, finding.check), finding)
    return list(findings.values())


def to_sarif(findings: list[Finding], *, root: Path, tool_version: str) -> dict[str, Any]:
    """Render findings as SARIF, one run per tool, that GitHub code scanning ingests.

    Args:
        findings: The findings to report.
        root: The project root; paths under it are reported relative to it.
        tool_version: The cmakeless version, recorded as the driver version.

    Returns:
        The SARIF document; a clean report still holds one empty run, which is
        what clears earlier alerts.
    """
    tools = sorted({finding.tool for finding in findings}) or [_CLANG_TIDY]
    runs = [
        _run([f for f in findings if f.tool == tool], tool, root=root, tool_version=tool_version)
        for tool in tools
    ]
    return {"$schema": _SARIF_SCHEMA, "version": "2.1.0", "runs": runs}


def _run(findings: list[Finding], tool: str, *, root: Path, tool_version: str) -> dict[str, Any]:
    """Render one tool's findings as a SARIF run.

    Args:
        findings: That tool's findings.
        tool: The tool name.
        root: The project root.
        tool_version: The cmakeless version.

    Returns:
        The run object.
    """
    rules = sorted({finding.check for finding in findings})
    driver = {
        "name": f"{tool} (via cmakeless)",
        "version": tool_version,
        "rules": [{"id": rule} for rule in rules],
    }
    return {
        "tool": {"driver": driver},
        "results": [_result(finding, root) for finding in findings],
    }


def _result(finding: Finding, root: Path) -> dict[str, Any]:
    """Render one finding as a SARIF result.

    Args:
        finding: The finding.
        root: The project root.

    Returns:
        The result object.
    """
    path = Path(finding.file)
    uri = path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()
    return {
        "ruleId": finding.check,
        "level": finding.level,
        "message": {"text": finding.message},
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {"startLine": finding.line, "startColumn": finding.column},
                }
            }
        ],
    }
