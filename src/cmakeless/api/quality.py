"""The quality policy: which checks a project holds itself to, as plain switches."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from cmakeless.api.rules import Rules
from cmakeless.errors import ConfigurationError
from cmakeless.model.nodes import SANITIZERS

_MAX_PERCENT = 100
_STRICT_FUZZ_SECONDS = 30


@dataclass(frozen=True, slots=True, kw_only=True)
class Quality:
    """What 'cmakeless check' enforces, one switch per check.

    The defaults catch most bugs with no configuration files: a project's own
    .clang-format and .clang-tidy are used when present, and built-in ones
    when not.

    Attributes:
        format: True to require clang-format's layout, or a style name such
            as "google" to use instead of the project's own.
        tidy: True for clang-tidy, or a Rules set to choose the checks.
        cppcheck: True for cppcheck's independent analysis.
        spelling: True to look for misspelled words with codespell.
        sanitize: The sanitizers the test suite runs under. Any the compiler
            does not support are left out, and the report says so.
        threads: True to run the tests again under ThreadSanitizer.
        memcheck: True to run the tests again under Valgrind.
        fuzz_seconds: How long to run each fuzz target; 0 for never.
        min_coverage: The line coverage percentage tests must reach, or None.
        docs: True to fail on Doxygen warnings.
        exclude: Root-relative files, directories, or globs no check reads.
    """

    format: bool | str = True
    tidy: bool | Rules = True
    cppcheck: bool = True
    spelling: bool = False
    sanitize: Sequence[str] = ("address", "undefined")
    threads: bool = False
    memcheck: bool = False
    fuzz_seconds: int = 0
    min_coverage: float | None = None
    docs: bool = False
    exclude: Sequence[str] = ()

    def __post_init__(self) -> None:
        """Reject values that could never work, where they were written.

        Raises:
            ConfigurationError: When a setting is out of range or unknown.
        """
        for name in ("sanitize", "exclude"):
            if isinstance(getattr(self, name), str):
                raise ConfigurationError(
                    f"Quality({name}=...) takes a list, for example [{getattr(self, name)!r}]."
                )
        unknown = sorted(set(self.sanitize) - SANITIZERS)
        if unknown:
            raise ConfigurationError(
                f"Quality(sanitize=...) does not know {', '.join(unknown)}. "
                f"Pick from: {', '.join(sorted(SANITIZERS))}."
            )
        if self.fuzz_seconds < 0:
            raise ConfigurationError(f"Quality(fuzz_seconds={self.fuzz_seconds}) is negative.")
        if self.min_coverage is not None and not 0 <= self.min_coverage <= _MAX_PERCENT:
            raise ConfigurationError(
                f"Quality(min_coverage={self.min_coverage}) must be a percentage from 0 to 100."
            )

    @classmethod
    def strict(cls, *, min_coverage: float | None = None, exclude: Sequence[str] = ()) -> Quality:
        """Turn every check on, including the slow ones.

        Args:
            min_coverage: The line coverage percentage to require, or None.
            exclude: Files, directories, or globs no check reads.

        Returns:
            The policy.
        """
        return cls(
            spelling=True,
            threads=True,
            memcheck=True,
            fuzz_seconds=_STRICT_FUZZ_SECONDS,
            min_coverage=min_coverage,
            docs=True,
            exclude=exclude,
        )
