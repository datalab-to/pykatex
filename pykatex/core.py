"""Standalone Python interface to KaTeX via QuickJS.

Mental model: ``Options`` mirrors KaTeX's JavaScript settings with KaTeX's own
defaults, ``Limits`` bounds QuickJS execution time, memory, and stack depth, and
four pure functions (``render``, ``parse``, ``check``, ``check_batch``) execute
against thread-local QuickJS runtimes so multi-threaded callers scale across CPU
cores without sharing mutable JS state.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from concurrent.futures import Executor, ThreadPoolExecutor
from dataclasses import dataclass, replace
import math
from pathlib import Path
from typing import Any, Literal, overload

from pykatex import _runtime

BundleError = _runtime.BundleError
Limits = _runtime.Limits
DEFAULT_LIMITS = _runtime.DEFAULT_LIMITS

OutputMode = Literal["html", "mathml", "htmlAndMathml"]
StrictMode = Literal["warn", "ignore", "error"] | bool

_VALID_OUTPUTS = frozenset(("html", "mathml", "htmlAndMathml"))
_DEFAULT_CHUNK_SIZE = 256
_UNSET: Any = object()


@dataclass(frozen=True, slots=True)
class KaTeXWarning:
    """A strict-mode warning emitted by KaTeX."""

    code: str
    message: str


def _check_non_negative_number(name: str, value: Any) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number, got {value!r}")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite non-negative number, got {value!r}")


@dataclass(frozen=True, slots=True)
class Options:
    """KaTeX options with KaTeX's own defaults."""

    display_mode: bool = False
    output: OutputMode = "htmlAndMathml"
    leqno: bool = False
    fleqn: bool = False
    throw_on_error: bool = True
    error_color: str = "#cc0000"
    macros: Mapping[str, str] | None = None
    min_rule_thickness: float | None = None
    color_is_text_color: bool = False
    max_size: float | None = None
    max_expand: int = 1000
    strict: StrictMode = "warn"
    trust: bool = False
    mhchem: bool = False

    def __post_init__(self) -> None:
        if self.output not in _VALID_OUTPUTS:
            raise ValueError(
                f"invalid output {self.output!r}; expected one of {sorted(_VALID_OUTPUTS)}"
            )
        if not (isinstance(self.strict, bool) or self.strict in ("warn", "ignore", "error")):
            raise ValueError(
                f"invalid strict mode {self.strict!r}; expected 'warn', 'ignore', 'error', or bool"
            )
        if isinstance(self.max_expand, bool) or not isinstance(self.max_expand, int) or self.max_expand < 0:
            raise ValueError(
                f"max_expand must be a non-negative int, got {self.max_expand!r}"
            )
        if self.min_rule_thickness is not None:
            _check_non_negative_number("min_rule_thickness", self.min_rule_thickness)
        if self.max_size is not None:
            _check_non_negative_number("max_size", self.max_size)
        if self.macros is not None:
            if not isinstance(self.macros, Mapping):
                raise TypeError(
                    f"macros must be a Mapping[str, str] or None, got {type(self.macros).__name__}"
                )
            for k, v in self.macros.items():
                if not isinstance(k, str) or not isinstance(v, str):
                    raise TypeError(
                        f"macros entries must map str to str, got ({k!r}: {v!r})"
                    )


DEFAULT_OPTIONS = Options()


@dataclass(frozen=True, slots=True)
class RenderResult:
    """Rendered KaTeX output paired with any strict-mode warnings."""

    output: str
    warnings: tuple[KaTeXWarning, ...] = ()


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Validation outcome for a single LaTeX equation."""

    tex: str
    valid: bool
    error: str | None = None
    warnings: tuple[KaTeXWarning, ...] = ()

    def __bool__(self) -> bool:
        return self.valid


class KaTeXError(ValueError):
    """Raised when KaTeX fails to parse or render an equation."""

    def __init__(
        self,
        message: str,
        *,
        tex: str,
        warnings: tuple[KaTeXWarning, ...] = (),
    ) -> None:
        super().__init__(message)
        self.tex = tex
        self.warnings = warnings


def _resolve_options(
    options: Options | None,
    *,
    display_mode: Any = _UNSET,
    output: Any = _UNSET,
    leqno: Any = _UNSET,
    fleqn: Any = _UNSET,
    throw_on_error: Any = _UNSET,
    error_color: Any = _UNSET,
    macros: Any = _UNSET,
    min_rule_thickness: Any = _UNSET,
    color_is_text_color: Any = _UNSET,
    max_size: Any = _UNSET,
    max_expand: Any = _UNSET,
    strict: Any = _UNSET,
    trust: Any = _UNSET,
    mhchem: Any = _UNSET,
) -> Options:
    base = DEFAULT_OPTIONS if options is None else options
    updates = {
        k: v
        for k, v in (
            ("display_mode", display_mode),
            ("output", output),
            ("leqno", leqno),
            ("fleqn", fleqn),
            ("throw_on_error", throw_on_error),
            ("error_color", error_color),
            ("macros", macros),
            ("min_rule_thickness", min_rule_thickness),
            ("color_is_text_color", color_is_text_color),
            ("max_size", max_size),
            ("max_expand", max_expand),
            ("strict", strict),
            ("trust", trust),
            ("mhchem", mhchem),
        )
        if v is not _UNSET
    }
    return replace(base, **updates) if updates else base


def _js_options(opts: Options) -> dict[str, Any]:
    out: dict[str, Any] = {
        "displayMode": opts.display_mode,
        "output": opts.output,
        "leqno": opts.leqno,
        "fleqn": opts.fleqn,
        "throwOnError": opts.throw_on_error,
        "errorColor": opts.error_color,
        "colorIsTextColor": opts.color_is_text_color,
        "maxExpand": opts.max_expand,
        "strict": opts.strict,
        "trust": opts.trust,
    }
    if opts.macros is not None:
        out["macros"] = dict(opts.macros)
    if opts.min_rule_thickness is not None:
        out["minRuleThickness"] = opts.min_rule_thickness
    if opts.max_size is not None:
        out["maxSize"] = opts.max_size
    return out


def _as_warnings(raw: list[dict[str, str]] | None) -> tuple[KaTeXWarning, ...]:
    if not raw:
        return ()
    return tuple(KaTeXWarning(code=w["code"], message=w["message"]) for w in raw)


def _as_path(katex_js: Path | str | None) -> Path | None:
    return None if katex_js is None else Path(katex_js)


def _check_str(tex: Any) -> str:
    if not isinstance(tex, str):
        raise TypeError(f"tex must be a str, got {type(tex).__name__}")
    return tex


def version(*, katex_js: Path | str | None = None) -> str:
    """Return the version of the KaTeX JavaScript bundle."""
    return _runtime.katex_version(_as_path(katex_js))


@overload
def render(
    tex: str,
    *,
    options: Options | None = None,
    limits: Limits | None = None,
    katex_js: Path | str | None = None,
    include_warnings: Literal[False] = False,
    display_mode: bool = ...,
    output: OutputMode = ...,
    leqno: bool = ...,
    fleqn: bool = ...,
    throw_on_error: bool = ...,
    error_color: str = ...,
    macros: Mapping[str, str] | None = ...,
    min_rule_thickness: float | None = ...,
    color_is_text_color: bool = ...,
    max_size: float | None = ...,
    max_expand: int = ...,
    strict: StrictMode = ...,
    trust: bool = ...,
    mhchem: bool = ...,
) -> str: ...


@overload
def render(
    tex: str,
    *,
    options: Options | None = None,
    limits: Limits | None = None,
    katex_js: Path | str | None = None,
    include_warnings: Literal[True],
    display_mode: bool = ...,
    output: OutputMode = ...,
    leqno: bool = ...,
    fleqn: bool = ...,
    throw_on_error: bool = ...,
    error_color: str = ...,
    macros: Mapping[str, str] | None = ...,
    min_rule_thickness: float | None = ...,
    color_is_text_color: bool = ...,
    max_size: float | None = ...,
    max_expand: int = ...,
    strict: StrictMode = ...,
    trust: bool = ...,
    mhchem: bool = ...,
) -> RenderResult: ...


@overload
def render(
    tex: str,
    *,
    options: Options | None = None,
    limits: Limits | None = None,
    katex_js: Path | str | None = None,
    include_warnings: bool,
    display_mode: bool = ...,
    output: OutputMode = ...,
    leqno: bool = ...,
    fleqn: bool = ...,
    throw_on_error: bool = ...,
    error_color: str = ...,
    macros: Mapping[str, str] | None = ...,
    min_rule_thickness: float | None = ...,
    color_is_text_color: bool = ...,
    max_size: float | None = ...,
    max_expand: int = ...,
    strict: StrictMode = ...,
    trust: bool = ...,
    mhchem: bool = ...,
) -> str | RenderResult: ...


def render(
    tex: str,
    *,
    options: Options | None = None,
    limits: Limits | None = None,
    katex_js: Path | str | None = None,
    include_warnings: bool = False,
    display_mode: bool = _UNSET,
    output: OutputMode = _UNSET,
    leqno: bool = _UNSET,
    fleqn: bool = _UNSET,
    throw_on_error: bool = _UNSET,
    error_color: str = _UNSET,
    macros: Mapping[str, str] | None = _UNSET,
    min_rule_thickness: float | None = _UNSET,
    color_is_text_color: bool = _UNSET,
    max_size: float | None = _UNSET,
    max_expand: int = _UNSET,
    strict: StrictMode = _UNSET,
    trust: bool = _UNSET,
    mhchem: bool = _UNSET,
) -> str | RenderResult:
    """Render a LaTeX equation to HTML and/or MathML using KaTeX.

    Args:
        tex: Raw LaTeX equation string (without outer math delimiters).
        options: Base ``Options``; individual keyword arguments override fields.
        limits: QuickJS time, memory, and stack bounds.
        katex_js: Optional path to a custom ``katex.min.js`` bundle.
        include_warnings: If True, return ``RenderResult(output, warnings)``.

    Returns:
        Rendered markup string, or ``RenderResult`` when ``include_warnings=True``.

    Raises:
        KaTeXError: When KaTeX fails and ``throw_on_error=True`` or QuickJS aborts.
    """
    _check_str(tex)
    opts = _resolve_options(
        options,
        display_mode=display_mode,
        output=output,
        leqno=leqno,
        fleqn=fleqn,
        throw_on_error=throw_on_error,
        error_color=error_color,
        macros=macros,
        min_rule_thickness=min_rule_thickness,
        color_is_text_color=color_is_text_color,
        max_size=max_size,
        max_expand=max_expand,
        strict=strict,
        trust=trust,
        mhchem=mhchem,
    )
    try:
        res = _runtime.call(
            {"op": "render", "tex": tex, "options": _js_options(opts)},
            mhchem=opts.mhchem,
            katex_js=_as_path(katex_js),
            limits=limits,
        )
    except _runtime.RuntimeFailure as exc:
        raise KaTeXError(str(exc), tex=tex) from None

    warnings = _as_warnings(res.get("warnings"))
    if not res["ok"]:
        raise KaTeXError(res["error"], tex=tex, warnings=warnings)
    if include_warnings:
        return RenderResult(output=res["output"], warnings=warnings)
    return res["output"]


def parse(
    tex: str,
    *,
    options: Options | None = None,
    limits: Limits | None = None,
    katex_js: Path | str | None = None,
    display_mode: bool = _UNSET,
    macros: Mapping[str, str] | None = _UNSET,
    color_is_text_color: bool = _UNSET,
    max_size: float | None = _UNSET,
    max_expand: int = _UNSET,
    strict: StrictMode = _UNSET,
    trust: bool = _UNSET,
    mhchem: bool = _UNSET,
) -> list[dict[str, Any]]:
    """Parse a LaTeX equation via ``katex.__parse`` into plain Python AST nodes.

    Source locations (``loc``) keep ``start`` and ``end`` offsets with the
    back-reference to KaTeX's lexer stripped.

    Args:
        tex: Raw LaTeX equation string.
        options: Base ``Options``; keyword arguments override fields.
        limits: QuickJS time, memory, and stack bounds.
        katex_js: Optional path to a custom ``katex.min.js`` bundle.

    Returns:
        List of KaTeX ParseNode dictionaries.

    Raises:
        KaTeXError: When KaTeX fails to parse ``tex`` or QuickJS aborts.
    """
    _check_str(tex)
    opts = _resolve_options(
        options,
        display_mode=display_mode,
        macros=macros,
        color_is_text_color=color_is_text_color,
        max_size=max_size,
        max_expand=max_expand,
        strict=strict,
        trust=trust,
        mhchem=mhchem,
    )
    try:
        res = _runtime.call(
            {"op": "parse", "tex": tex, "options": _js_options(opts)},
            mhchem=opts.mhchem,
            katex_js=_as_path(katex_js),
            limits=limits,
        )
    except _runtime.RuntimeFailure as exc:
        raise KaTeXError(str(exc), tex=tex) from None

    if not res["ok"]:
        raise KaTeXError(res["error"], tex=tex, warnings=_as_warnings(res.get("warnings")))
    return res["ast"]


def check(
    tex: str,
    *,
    parse_only: bool = False,
    options: Options | None = None,
    limits: Limits | None = None,
    katex_js: Path | str | None = None,
    display_mode: bool = _UNSET,
    output: OutputMode = _UNSET,
    macros: Mapping[str, str] | None = _UNSET,
    color_is_text_color: bool = _UNSET,
    max_size: float | None = _UNSET,
    max_expand: int = _UNSET,
    strict: StrictMode = _UNSET,
    trust: bool = _UNSET,
    mhchem: bool = _UNSET,
) -> CheckResult:
    """Validate a single LaTeX equation and return its error and strict warnings.

    When ``parse_only=True``, KaTeX skips HTML/MathML tree building (~4x faster)
    at the cost of omitting build-phase strict warnings (such as
    ``symbolNotInFont``) and rare builder-only errors (such as malformed
    ``\\htmlData`` attributes).

    Engine aborts (timeout, OOM, stack overflow) are caught and reported as
    ``CheckResult(valid=False, error=...)`` so pathological inputs never crash
    workers.
    """
    _check_str(tex)
    opts = _resolve_options(
        options,
        display_mode=display_mode,
        output=output,
        macros=macros,
        color_is_text_color=color_is_text_color,
        max_size=max_size,
        max_expand=max_expand,
        strict=strict,
        trust=trust,
        mhchem=mhchem,
    )
    return _check_one(tex, parse_only, opts, limits, _as_path(katex_js))


def _check_one(
    tex: str,
    parse_only: bool,
    opts: Options,
    limits: Limits | None,
    katex_path: Path | None,
) -> CheckResult:
    try:
        res = _runtime.call(
            {
                "op": "check",
                "tex": tex,
                "parseOnly": parse_only,
                "options": _js_options(opts),
            },
            mhchem=opts.mhchem,
            katex_js=katex_path,
            limits=limits,
        )
    except _runtime.RuntimeFailure as exc:
        return CheckResult(tex=tex, valid=False, error=str(exc))
    return CheckResult(
        tex=tex,
        valid=res["valid"],
        error=res["error"],
        warnings=_as_warnings(res.get("warnings")),
    )


def _chunk_limits(limits: Limits | None, chunk_len: int) -> Limits | None:
    if limits is None or chunk_len <= 1:
        return limits
    # Note: give multi-equation chunks enough cumulative time so tight per-
    # equation limits (e.g. 5 ms) do not falsely abort healthy chunks, while
    # capping at 5s so a hung equation still falls back quickly.
    chunk_ms = min(limits.time_limit_ms * chunk_len, max(limits.time_limit_ms, 5000))
    if chunk_ms == limits.time_limit_ms:
        return limits
    return replace(limits, time_limit_ms=chunk_ms)


def _check_chunk(
    chunk: list[str],
    parse_only: bool,
    opts: Options,
    js_opts: dict[str, Any],
    limits: Limits | None,
    katex_path: Path | None,
) -> list[CheckResult]:
    try:
        res = _runtime.call(
            {
                "op": "check_batch",
                "equations": chunk,
                "parseOnly": parse_only,
                "options": js_opts,
            },
            mhchem=opts.mhchem,
            katex_js=katex_path,
            limits=_chunk_limits(limits, len(chunk)),
        )
    except _runtime.RuntimeFailure:
        # Note: isolate the offending equation(s) with exact per-equation limits
        # so one pathological input cannot fail healthy siblings in its chunk.
        return [_check_one(eq, parse_only, opts, limits, katex_path) for eq in chunk]
    return [
        CheckResult(
            tex=eq,
            valid=r["valid"],
            error=r["error"],
            warnings=_as_warnings(r.get("warnings")),
        )
        for eq, r in zip(chunk, res["results"], strict=True)
    ]


def check_batch(
    equations: Iterable[str],
    *,
    parse_only: bool = False,
    workers: int = 1,
    chunk_size: int | None = None,
    executor: Executor | None = None,
    options: Options | None = None,
    limits: Limits | None = None,
    katex_js: Path | str | None = None,
    display_mode: bool = _UNSET,
    output: OutputMode = _UNSET,
    macros: Mapping[str, str] | None = _UNSET,
    color_is_text_color: bool = _UNSET,
    max_size: float | None = _UNSET,
    max_expand: int = _UNSET,
    strict: StrictMode = _UNSET,
    trust: bool = _UNSET,
    mhchem: bool = _UNSET,
) -> list[CheckResult]:
    """Validate many equations in order, optionally across worker threads.

    Each worker thread uses its own QuickJS context and releases the GIL during
    JS evaluation, giving genuine multi-core scaling when ``workers > 1`` or
    when a shared ``executor`` is provided. Creating a fresh pool per call loads
    KaTeX once per worker (~12 ms each), so for repeated small batches prefer
    ``workers=1`` or pass a reusable ``ThreadPoolExecutor`` via ``executor``.

    When ``parse_only=True``, KaTeX skips HTML/MathML tree building (~4x faster)
    and omits build-phase warnings (such as ``symbolNotInFont``) and rare
    builder-only errors.

    ``limits.time_limit_ms`` applies to each chunk (with a capped cumulative
    budget) rather than each equation individually, and QuickJS measures CPU
    time process-wide across threads. If a chunk aborts, it falls back to
    per-equation checks with exact ``limits`` so healthy equations still pass.

    Args:
        equations: Iterable of LaTeX equation strings (not a bare ``str``).
        parse_only: Use ``katex.__parse`` instead of full rendering.
        workers: Number of worker threads (>= 1) when ``executor`` is None.
        chunk_size: Equations per JS bridge call (defaults to balanced chunks).
        executor: Optional reusable ``Executor`` (e.g. ``ThreadPoolExecutor``)
            to avoid re-initializing worker QuickJS contexts across calls.
        options: Base ``Options``; keyword arguments override fields.
        limits: QuickJS safety bounds.
        katex_js: Optional path to a custom ``katex.min.js`` bundle.

    Returns:
        List of ``CheckResult`` in the same order as ``equations``.
    """
    if isinstance(equations, (str, bytes)):
        raise TypeError(
            "equations must be an iterable of strings, not a bare str/bytes; "
            "use check() for a single equation"
        )
    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        raise ValueError(f"workers must be an int >= 1, got {workers!r}")
    if chunk_size is not None and (
        isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size < 1
    ):
        raise ValueError(f"chunk_size must be an int >= 1, got {chunk_size!r}")

    eqs = [_check_str(eq) for eq in equations]
    if not eqs:
        return []

    opts = _resolve_options(
        options,
        display_mode=display_mode,
        output=output,
        macros=macros,
        color_is_text_color=color_is_text_color,
        max_size=max_size,
        max_expand=max_expand,
        strict=strict,
        trust=trust,
        mhchem=mhchem,
    )
    js_opts = _js_options(opts)
    katex_path = _as_path(katex_js)

    n = len(eqs)
    pool_workers = (
        getattr(executor, "_max_workers", None) or max(workers, 2)
        if executor is not None
        else workers
    )
    if chunk_size is None:
        if pool_workers == 1:
            size = _DEFAULT_CHUNK_SIZE
        else:
            size = max(1, min(_DEFAULT_CHUNK_SIZE, math.ceil(n / (pool_workers * 2))))
    else:
        size = chunk_size

    chunks = [eqs[i : i + size] for i in range(0, n, size)]
    if (executor is None and workers == 1) or len(chunks) == 1:
        out: list[CheckResult] = []
        for ch in chunks:
            out.extend(_check_chunk(ch, parse_only, opts, js_opts, limits, katex_path))
        return out

    if executor is not None:
        futures = [
            executor.submit(_check_chunk, ch, parse_only, opts, js_opts, limits, katex_path)
            for ch in chunks
        ]
        out = []
        for fut in futures:
            out.extend(fut.result())
        return out

    n_workers = min(workers, len(chunks))
    with ThreadPoolExecutor(max_workers=n_workers) as pool:
        futures = [
            pool.submit(_check_chunk, ch, parse_only, opts, js_opts, limits, katex_path)
            for ch in chunks
        ]
        out = []
        for fut in futures:
            out.extend(fut.result())
    return out
