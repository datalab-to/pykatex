"""Legacy module path shim; re-exports compatibility symbols from ``pykatex._compat``."""

from __future__ import annotations

from pykatex._compat import (
    KaTeXPool,
    KaTeXValidator,
    ValidationResult,
    render_to_string,
    validate,
    validate_batch,
)

__all__ = [
    "KaTeXPool",
    "KaTeXValidator",
    "ValidationResult",
    "render_to_string",
    "validate",
    "validate_batch",
]
