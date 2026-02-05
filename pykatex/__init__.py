"""
PyKaTeX - Fast KaTeX equation validation for Python.

This library provides strict KaTeX-compatible validation of LaTeX equations.
It uses the actual KaTeX JavaScript library via QuickJS for 100% compatibility.

Features:
- Strict KaTeX conformance - same behavior as actual KaTeX
- High performance batch validation (~15,000 equations/second)
- Detailed error messages from KaTeX

Usage:
    from pykatex import validate, validate_batch, render_to_string

    # Simple validation
    is_valid, error = validate("E = mc^2")

    # Batch validation (faster for many equations)
    results = validate_batch(["x^2", "\\frac{a}{b}", "\\invalid"])

    # Fast batch validation (parse only, ~4x faster)
    results = validate_batch(equations, fast=True)

    # Render to HTML string
    html = render_to_string("E = mc^2", display_mode=True)
"""

from .validator import (
    KaTeXValidator,
    validate,
    validate_batch,
    render_to_string,
    ValidationResult,
)

__version__ = "0.1.0"
__all__ = [
    "KaTeXValidator",
    "validate",
    "validate_batch",
    "render_to_string",
    "ValidationResult",
]
