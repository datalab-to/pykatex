"""Standalone Python wrapper for KaTeX via QuickJS.

Core API:
    - ``render(tex, ...)``: render LaTeX to HTML and/or MathML (plus warnings).
    - ``parse(tex, ...)``: parse LaTeX via ``katex.__parse`` into Python AST dicts.
    - ``check(tex, ...)`` and ``check_batch(equations, ...)``: validate LaTeX
      with strict warnings, safety limits, and multi-thread scaling.
    - ``extract(text, ...)``: pure-Python math span extractor (importing
      ``pykatex`` does not load QuickJS until a KaTeX function is called).
"""

from __future__ import annotations

from pykatex._compat import (
    KaTeXPool,
    KaTeXValidator,
    ValidationResult,
    render_to_string,
    validate,
    validate_batch,
)
from pykatex._extract import Span, extract
from pykatex.core import (
    BundleError,
    CheckResult,
    KaTeXError,
    KaTeXWarning,
    Limits,
    Options,
    RenderResult,
    check,
    check_batch,
    parse,
    render,
    version,
)

__version__ = "0.2.0"

__all__ = [
    "BundleError",
    "CheckResult",
    "KaTeXError",
    "KaTeXPool",
    "KaTeXValidator",
    "KaTeXWarning",
    "Limits",
    "Options",
    "RenderResult",
    "Span",
    "ValidationResult",
    "check",
    "check_batch",
    "extract",
    "parse",
    "render",
    "render_to_string",
    "validate",
    "validate_batch",
    "version",
]
