"""Backward-compatible shims for the original pykatex 0.1 API.

Delegates to ``pykatex.core`` while preserving the legacy defaults
(``display_mode=True``, ``strict="ignore"``, ``output="html"``).
"""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import os
from types import TracebackType

from pykatex import core


@dataclass
class ValidationResult:
    """Legacy validation result returned by ``validate_batch`` and ``KaTeXValidator``."""

    equation: str
    valid: bool
    error: str | None = None
    html: str | None = None

    def __bool__(self) -> bool:
        return self.valid


class KaTeXValidator:
    """Legacy validator wrapper around ``pykatex.core``."""

    def __init__(self, time_limit_ms: int = 5000, memory_limit_mb: int = 64) -> None:
        self._limits = core.Limits(
            time_limit_ms=time_limit_ms,
            memory_limit_mb=memory_limit_mb,
        )

    def validate(
        self,
        equation: str,
        display_mode: bool = True,
        return_html: bool = False,
    ) -> ValidationResult:
        if return_html:
            try:
                html = core.render(
                    equation,
                    display_mode=display_mode,
                    output="html",
                    strict="ignore",
                    throw_on_error=True,
                    limits=self._limits,
                )
                return ValidationResult(equation=equation, valid=True, html=html)
            except core.KaTeXError as exc:
                return ValidationResult(equation=equation, valid=False, error=str(exc))
        res = core.check(
            equation,
            display_mode=display_mode,
            output="html",
            strict="ignore",
            limits=self._limits,
        )
        return ValidationResult(equation=equation, valid=res.valid, error=res.error)

    def validate_batch(
        self,
        equations: list[str],
        display_mode: bool = True,
        fast: bool = False,
    ) -> list[ValidationResult]:
        results = core.check_batch(
            equations,
            parse_only=fast,
            display_mode=display_mode,
            output="html",
            strict="ignore",
            limits=self._limits,
        )
        return [
            ValidationResult(equation=r.tex, valid=r.valid, error=r.error)
            for r in results
        ]

    def render_to_string(
        self,
        equation: str,
        display_mode: bool = True,
        output: core.OutputMode = "html",
        throw_on_error: bool = True,
    ) -> str:
        try:
            return core.render(
                equation,
                display_mode=display_mode,
                output=output,
                throw_on_error=throw_on_error,
                strict="ignore",
                limits=self._limits,
            )
        except core.KaTeXError as exc:
            if throw_on_error:
                raise ValueError(f"KaTeX error: {exc}") from None
            return ""

    def is_valid(self, equation: str, display_mode: bool = True) -> bool:
        return self.validate(equation, display_mode=display_mode).valid


class KaTeXPool:
    """Legacy thread pool maintaining a persistent executor inside a ``with`` block."""

    def __init__(
        self,
        num_workers: int | None = None,
        time_limit_ms: int = 5000,
        memory_limit_mb: int = 64,
    ) -> None:
        self._num_workers = num_workers or os.cpu_count() or 4
        self._limits = core.Limits(
            time_limit_ms=time_limit_ms,
            memory_limit_mb=memory_limit_mb,
        )
        self._executor: ThreadPoolExecutor | None = None

    def __enter__(self) -> KaTeXPool:
        self._executor = ThreadPoolExecutor(max_workers=self._num_workers)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if self._executor is not None:
            self._executor.shutdown(wait=True)
            self._executor = None

    def validate_batch(
        self,
        equations: list[str],
        chunk_size: int = 100,
        fast: bool = False,
        display_mode: bool = True,
    ) -> list[ValidationResult]:
        if self._executor is None:
            raise RuntimeError("KaTeXPool must be used as a context manager")
        if not equations:
            return []
        chunks = [
            equations[i : i + chunk_size]
            for i in range(0, len(equations), chunk_size)
        ]
        futures = [
            self._executor.submit(
                core.check_batch,
                ch,
                parse_only=fast,
                workers=1,
                chunk_size=len(ch),
                display_mode=display_mode,
                output="html",
                strict="ignore",
                limits=self._limits,
            )
            for ch in chunks
        ]
        out: list[ValidationResult] = []
        for fut in futures:
            out.extend(
                ValidationResult(equation=r.tex, valid=r.valid, error=r.error)
                for r in fut.result()
            )
        return out

    def validate_iter(
        self,
        equations: list[str],
        display_mode: bool = True,
    ) -> Iterator[ValidationResult]:
        if self._executor is None:
            raise RuntimeError("KaTeXPool must be used as a context manager")
        if not equations:
            return
        futures = [
            self._executor.submit(
                core.check,
                eq,
                display_mode=display_mode,
                output="html",
                strict="ignore",
                limits=self._limits,
            )
            for eq in equations
        ]
        for fut in as_completed(futures):
            r = fut.result()
            yield ValidationResult(equation=r.tex, valid=r.valid, error=r.error)


def validate(equation: str, display_mode: bool = True) -> tuple[bool, str | None]:
    """Legacy single-equation validator returning ``(valid, error)``."""
    res = core.check(
        equation,
        display_mode=display_mode,
        output="html",
        strict="ignore",
    )
    return res.valid, res.error


def validate_batch(
    equations: list[str],
    display_mode: bool = True,
    fast: bool = False,
) -> list[ValidationResult]:
    """Legacy batch validator returning ``list[ValidationResult]``."""
    results = core.check_batch(
        equations,
        parse_only=fast,
        display_mode=display_mode,
        output="html",
        strict="ignore",
    )
    return [
        ValidationResult(equation=r.tex, valid=r.valid, error=r.error)
        for r in results
    ]


def render_to_string(
    equation: str,
    display_mode: bool = True,
    output: core.OutputMode = "html",
    throw_on_error: bool = True,
) -> str:
    """Legacy HTML/MathML renderer."""
    try:
        return core.render(
            equation,
            display_mode=display_mode,
            output=output,
            throw_on_error=throw_on_error,
            strict="ignore",
        )
    except core.KaTeXError as exc:
        if throw_on_error:
            raise ValueError(f"KaTeX error: {exc}") from None
        return ""
