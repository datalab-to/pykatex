"""
KaTeX validator implementation using QuickJS for JavaScript execution.

This module provides thread-safe KaTeX validation by maintaining thread-local
JavaScript runtimes. Each thread gets its own QuickJS instance with KaTeX loaded.
"""

import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

try:
    import quickjs
except ImportError as e:
    raise ImportError(
        "quickjs is required for pykatex. Install with: pip install quickjs"
    ) from e


# Path to bundled KaTeX JavaScript
KATEX_JS_PATH = Path(__file__).parent / "assets" / "katex.min.js"


@dataclass
class ValidationResult:
    """Result of validating a KaTeX equation."""

    equation: str
    valid: bool
    error: str | None = None
    html: str | None = None

    def __bool__(self) -> bool:
        return self.valid


class KaTeXValidator:
    """
    Thread-safe KaTeX validator.

    Each instance maintains its own QuickJS runtime with KaTeX loaded.
    For multi-threaded usage, use KaTeXPool or create one validator per thread.

    Example:
        validator = KaTeXValidator()
        result = validator.validate("E = mc^2")
        print(result.valid)  # True

        # Batch validation
        results = validator.validate_batch(["x^2", "\\frac{a}{b}"])
    """

    def __init__(self, time_limit_ms: int = 5000, memory_limit_mb: int = 64):
        """
        Initialize a KaTeX validator.

        Args:
            time_limit_ms: Maximum time for JS execution (milliseconds)
            memory_limit_mb: Maximum memory for JS runtime (megabytes)
        """
        self._time_limit_ms = time_limit_ms
        self._memory_limit_mb = memory_limit_mb
        self._lock = threading.Lock()
        self._katex_func = None
        self._initialize()

    def _initialize(self) -> None:
        """Initialize the QuickJS runtime with KaTeX."""
        if not KATEX_JS_PATH.exists():
            raise FileNotFoundError(f"KaTeX JS not found at {KATEX_JS_PATH}")

        katex_js = KATEX_JS_PATH.read_text(encoding="utf-8")

        # Create a wrapper function that validates equations
        # We pass equations as JSON to handle escaping properly
        js_code = f"""
        {katex_js}

        function validateEquation(equationJson) {{
            var data = JSON.parse(equationJson);
            var equation = data.equation;
            var displayMode = data.displayMode || false;
            var output = data.output || "html";
            var throwOnError = data.throwOnError !== false;

            try {{
                var html = katex.renderToString(equation, {{
                    displayMode: displayMode,
                    throwOnError: throwOnError,
                    output: output,
                    strict: false
                }});
                return JSON.stringify({{
                    valid: true,
                    error: null,
                    html: html
                }});
            }} catch (e) {{
                return JSON.stringify({{
                    valid: false,
                    error: e.message || String(e),
                    html: null
                }});
            }}
        }}

        function validateBatch(optionsJson) {{
            var options = JSON.parse(optionsJson);
            var equations = options.equations;
            var displayMode = options.displayMode !== false;
            var results = [];
            for (var i = 0; i < equations.length; i++) {{
                var eq = equations[i];
                try {{
                    katex.renderToString(eq, {{
                        displayMode: displayMode,
                        throwOnError: true,
                        strict: false
                    }});
                    results.push({{valid: true, error: null}});
                }} catch (e) {{
                    results.push({{valid: false, error: e.message || String(e)}});
                }}
            }}
            return JSON.stringify(results);
        }}

        // Fast validation using __parse (internal KaTeX parser) - skips HTML generation
        function validateBatchFast(optionsJson) {{
            var options = JSON.parse(optionsJson);
            var equations = options.equations;
            var displayMode = options.displayMode !== false;
            var results = [];
            for (var i = 0; i < equations.length; i++) {{
                var eq = equations[i];
                try {{
                    // Use katex.__parse for validation only (faster than renderToString)
                    katex.__parse(eq, {{
                        displayMode: displayMode,
                        strict: false
                    }});
                    results.push({{valid: true, error: null}});
                }} catch (e) {{
                    results.push({{valid: false, error: e.message || String(e)}});
                }}
            }}
            return JSON.stringify(results);
        }}

        function renderToString(optionsJson) {{
            var options = JSON.parse(optionsJson);
            var equation = options.equation;
            delete options.equation;

            // Set defaults
            if (options.throwOnError === undefined) options.throwOnError = true;
            if (options.strict === undefined) options.strict = false;

            try {{
                var html = katex.renderToString(equation, options);
                return JSON.stringify({{
                    success: true,
                    html: html,
                    error: null
                }});
            }} catch (e) {{
                return JSON.stringify({{
                    success: false,
                    html: null,
                    error: e.message || String(e)
                }});
            }}
        }}
        """

        self._validate_func = quickjs.Function("validateEquation", js_code)
        self._validate_func.set_time_limit(self._time_limit_ms / 1000)
        self._validate_func.set_memory_limit(self._memory_limit_mb * 1024 * 1024)

        self._batch_func = quickjs.Function("validateBatch", js_code)
        self._batch_func.set_time_limit(self._time_limit_ms / 1000)
        self._batch_func.set_memory_limit(self._memory_limit_mb * 1024 * 1024)

        self._batch_fast_func = quickjs.Function("validateBatchFast", js_code)
        self._batch_fast_func.set_time_limit(self._time_limit_ms / 1000)
        self._batch_fast_func.set_memory_limit(self._memory_limit_mb * 1024 * 1024)

        self._render_func = quickjs.Function("renderToString", js_code)
        self._render_func.set_time_limit(self._time_limit_ms / 1000)
        self._render_func.set_memory_limit(self._memory_limit_mb * 1024 * 1024)

    def validate(
        self,
        equation: str,
        display_mode: bool = True,
        return_html: bool = False,
    ) -> ValidationResult:
        """
        Validate a single KaTeX equation.

        Args:
            equation: LaTeX equation string
            display_mode: Use display mode (centered, larger operators)
            return_html: Include rendered HTML in result

        Returns:
            ValidationResult with valid status, optional error, and optional HTML
        """
        with self._lock:
            input_data = json.dumps(
                {
                    "equation": equation,
                    "displayMode": display_mode,
                    "throwOnError": True,
                }
            )
            result_json = self._validate_func(input_data)
            result = json.loads(result_json)

            return ValidationResult(
                equation=equation,
                valid=result["valid"],
                error=result.get("error"),
                html=result.get("html") if return_html else None,
            )

    def validate_batch(
        self,
        equations: list[str],
        display_mode: bool = True,
        fast: bool = False,
    ) -> list[ValidationResult]:
        """
        Validate multiple equations efficiently.

        Args:
            equations: List of LaTeX equation strings
            display_mode: Use display mode
            fast: If True, use fast validation (parse only, no HTML generation).
                  This is ~3x faster but uses internal KaTeX API.

        Returns:
            List of ValidationResult for each equation
        """
        if not equations:
            return []

        with self._lock:
            input_json = json.dumps({
                "equations": equations,
                "displayMode": display_mode,
            })
            func = self._batch_fast_func if fast else self._batch_func
            result_json = func(input_json)
            results = json.loads(result_json)

            return [
                ValidationResult(
                    equation=eq,
                    valid=r["valid"],
                    error=r.get("error"),
                )
                for eq, r in zip(equations, results)
            ]

    def render_to_string(
        self,
        equation: str,
        display_mode: bool = True,
        output: str = "html",
        throw_on_error: bool = True,
    ) -> str:
        """
        Render equation to HTML string.

        Args:
            equation: LaTeX equation string
            display_mode: Use display mode
            output: Output format ("html", "mathml", or "htmlAndMathml")
            throw_on_error: Raise exception on invalid equation

        Returns:
            Rendered HTML string

        Raises:
            ValueError: If equation is invalid and throw_on_error is True
        """
        with self._lock:
            options = {
                "equation": equation,
                "displayMode": display_mode,
                "output": output,
                "throwOnError": throw_on_error,
            }
            result_json = self._render_func(json.dumps(options))
            result = json.loads(result_json)

            if not result["success"]:
                if throw_on_error:
                    raise ValueError(f"KaTeX error: {result['error']}")
                return ""

            return result["html"]

    def is_valid(self, equation: str, display_mode: bool = True) -> bool:
        """
        Quick check if equation is valid.

        Args:
            equation: LaTeX equation string
            display_mode: Use display mode

        Returns:
            True if valid, False otherwise
        """
        return self.validate(equation, display_mode).valid


class KaTeXPool:
    """
    Thread pool for parallel KaTeX validation.

    Each worker thread has its own KaTeXValidator instance to ensure
    thread safety with QuickJS (which is thread-hostile).

    Example:
        with KaTeXPool(num_workers=4) as pool:
            results = pool.validate_batch(equations)

        # Or with iterator for streaming results
        with KaTeXPool(num_workers=4) as pool:
            for result in pool.validate_iter(equations):
                print(result.equation, result.valid)
    """

    def __init__(
        self,
        num_workers: int | None = None,
        time_limit_ms: int = 5000,
        memory_limit_mb: int = 64,
    ):
        """
        Initialize thread pool for parallel validation.

        Args:
            num_workers: Number of worker threads (defaults to CPU count)
            time_limit_ms: Maximum time for JS execution per equation
            memory_limit_mb: Maximum memory per JS runtime
        """
        self._num_workers = num_workers or os.cpu_count() or 4
        self._time_limit_ms = time_limit_ms
        self._memory_limit_mb = memory_limit_mb
        self._executor: ThreadPoolExecutor | None = None
        self._thread_validators: dict[int, KaTeXValidator] = {}
        self._validators_lock = threading.Lock()

    def _get_validator(self) -> KaTeXValidator:
        """Get or create a validator for the current thread."""
        thread_id = threading.get_ident()
        with self._validators_lock:
            if thread_id not in self._thread_validators:
                self._thread_validators[thread_id] = KaTeXValidator(
                    time_limit_ms=self._time_limit_ms,
                    memory_limit_mb=self._memory_limit_mb,
                )
            return self._thread_validators[thread_id]

    def __enter__(self) -> "KaTeXPool":
        self._executor = ThreadPoolExecutor(max_workers=self._num_workers)
        # Pre-warm all workers by creating validators
        self._warm_up()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._executor:
            self._executor.shutdown(wait=True)
            self._executor = None
        self._thread_validators.clear()

    def _warm_up(self) -> None:
        """Pre-initialize validators in all worker threads."""
        if self._executor is None:
            return

        def init_validator():
            # This triggers validator creation for this thread
            self._get_validator()
            return True

        # Submit one init task per worker to ensure all threads are warmed up
        futures = [self._executor.submit(init_validator) for _ in range(self._num_workers)]
        for f in futures:
            f.result()  # Wait for all to complete

    def _validate_single(self, equation: str) -> ValidationResult:
        """Validate a single equation using thread-local validator."""
        validator = self._get_validator()
        return validator.validate(equation)

    def _validate_chunk(
        self, equations: list[str], fast: bool = False
    ) -> list[ValidationResult]:
        """Validate a chunk of equations using thread-local validator."""
        validator = self._get_validator()
        return validator.validate_batch(equations, fast=fast)

    def validate_batch(
        self,
        equations: list[str],
        chunk_size: int = 100,
        fast: bool = False,
    ) -> list[ValidationResult]:
        """
        Validate equations in parallel using thread pool.

        Args:
            equations: List of equations to validate
            chunk_size: Number of equations per chunk (for batch efficiency)
            fast: If True, use fast validation (parse only, no HTML generation)

        Returns:
            List of ValidationResult in same order as input
        """
        if not equations:
            return []

        if self._executor is None:
            raise RuntimeError("KaTeXPool must be used as a context manager")

        # Split into chunks for batch processing
        chunks = [
            equations[i : i + chunk_size]
            for i in range(0, len(equations), chunk_size)
        ]

        # Submit all chunks
        futures = {
            self._executor.submit(self._validate_chunk, chunk, fast): i
            for i, chunk in enumerate(chunks)
        }

        # Collect results in order
        results_by_chunk: dict[int, list[ValidationResult]] = {}
        for future in as_completed(futures):
            chunk_idx = futures[future]
            results_by_chunk[chunk_idx] = future.result()

        # Flatten results in original order
        all_results = []
        for i in range(len(chunks)):
            all_results.extend(results_by_chunk[i])

        return all_results

    def validate_iter(
        self,
        equations: list[str],
    ) -> Iterator[ValidationResult]:
        """
        Validate equations and yield results as they complete.

        Note: Results may not be in the same order as input.

        Args:
            equations: List of equations to validate

        Yields:
            ValidationResult as each equation is validated
        """
        if not equations:
            return

        if self._executor is None:
            raise RuntimeError("KaTeXPool must be used as a context manager")

        futures = {
            self._executor.submit(self._validate_single, eq): eq
            for eq in equations
        }

        for future in as_completed(futures):
            yield future.result()


# Thread-local storage for default validator
_thread_local = threading.local()


def _get_default_validator() -> KaTeXValidator:
    """Get thread-local default validator."""
    if not hasattr(_thread_local, "validator"):
        _thread_local.validator = KaTeXValidator()
    return _thread_local.validator


def validate(
    equation: str,
    display_mode: bool = True,
) -> tuple[bool, str | None]:
    """
    Validate a KaTeX equation.

    This is a convenience function that uses a thread-local validator.

    Args:
        equation: LaTeX equation string
        display_mode: Use display mode

    Returns:
        Tuple of (is_valid, error_message or None)
    """
    result = _get_default_validator().validate(equation, display_mode)
    return result.valid, result.error


def validate_batch(
    equations: list[str],
    display_mode: bool = True,
    fast: bool = False,
) -> list[ValidationResult]:
    """
    Validate multiple equations.

    This is a convenience function that uses a thread-local validator.

    Args:
        equations: List of LaTeX equation strings
        display_mode: Use display mode
        fast: If True, use fast validation (parse only, no HTML generation)

    Returns:
        List of ValidationResult
    """
    return _get_default_validator().validate_batch(equations, display_mode, fast=fast)


def render_to_string(
    equation: str,
    display_mode: bool = True,
    output: str = "html",
    throw_on_error: bool = True,
) -> str:
    """
    Render equation to HTML string.

    This is a convenience function that uses a thread-local validator.

    Args:
        equation: LaTeX equation string
        display_mode: Use display mode
        output: Output format ("html", "mathml", or "htmlAndMathml")
        throw_on_error: Raise exception on invalid equation

    Returns:
        Rendered HTML string
    """
    return _get_default_validator().render_to_string(
        equation, display_mode, output, throw_on_error
    )
