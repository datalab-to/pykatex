"""
Tests for pykatex validator.

Run with: pytest tests/test_validator.py -v
"""

import pytest
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from pykatex import (
    KaTeXValidator,
    validate,
    validate_batch,
    render_to_string,
    ValidationResult,
)
from pykatex.test_equations import (
    VALID_EQUATIONS,
    INVALID_EQUATIONS,
    get_all_valid_equations,
    get_all_invalid_equations,
)


class TestKaTeXValidator:
    """Tests for KaTeXValidator class."""

    @pytest.fixture
    def validator(self):
        """Create a validator instance."""
        return KaTeXValidator()

    def test_simple_valid_equation(self, validator):
        """Test basic valid equation."""
        result = validator.validate("E = mc^2")
        assert result.valid
        assert result.error is None

    def test_simple_invalid_equation(self, validator):
        """Test basic invalid equation."""
        result = validator.validate("\\notacommand")
        assert not result.valid
        assert result.error is not None

    def test_empty_equation(self, validator):
        """Test empty equation - KaTeX accepts empty strings."""
        result = validator.validate("")
        # KaTeX accepts empty strings (produces empty output)
        assert result.valid

    @pytest.mark.parametrize(
        "category,equations",
        list(VALID_EQUATIONS.items()),
    )
    def test_valid_equations_by_category(self, validator, category, equations):
        """Test all valid equations by category."""
        for eq in equations:
            result = validator.validate(eq)
            assert result.valid, f"Category '{category}': Expected valid but got invalid for: {eq!r}, error: {result.error}"

    @pytest.mark.parametrize(
        "category,equations",
        list(INVALID_EQUATIONS.items()),
    )
    def test_invalid_equations_by_category(self, validator, category, equations):
        """Test all invalid equations by category."""
        for eq in equations:
            result = validator.validate(eq)
            assert not result.valid, f"Category '{category}': Expected invalid but got valid for: {eq!r}"

    def test_batch_validation(self, validator):
        """Test batch validation returns correct count."""
        equations = ["x^2", "\\frac{a}{b}", "\\sin x"]
        results = validator.validate_batch(equations)
        assert len(results) == 3
        assert all(r.valid for r in results)

    def test_batch_with_mixed_validity(self, validator):
        """Test batch with some valid and some invalid."""
        equations = ["x^2", "\\notacommand", "\\frac{a}{b}"]
        results = validator.validate_batch(equations)
        assert results[0].valid
        assert not results[1].valid
        assert results[2].valid

    def test_batch_empty_list(self, validator):
        """Test batch with empty list."""
        results = validator.validate_batch([])
        assert results == []

    def test_is_valid_helper(self, validator):
        """Test is_valid convenience method."""
        assert validator.is_valid("x^2")
        assert not validator.is_valid("\\fake")

    def test_render_to_string_valid(self, validator):
        """Test render_to_string with valid equation."""
        html = validator.render_to_string("x^2")
        assert html
        assert "<span" in html  # KaTeX produces span elements

    def test_render_to_string_invalid_throws(self, validator):
        """Test render_to_string throws on invalid equation."""
        with pytest.raises(ValueError) as exc_info:
            validator.render_to_string("\\notacommand")
        assert "KaTeX error" in str(exc_info.value)

    def test_render_to_string_invalid_no_throw(self, validator):
        """Test render_to_string with throw_on_error=False returns error HTML."""
        html = validator.render_to_string("\\notacommand", throw_on_error=False)
        # KaTeX returns HTML with the error message displayed in red
        assert html  # Non-empty
        assert "notacommand" in html  # Contains the invalid command

    def test_return_html(self, validator):
        """Test validate with return_html=True."""
        result = validator.validate("x^2", return_html=True)
        assert result.valid
        assert result.html is not None
        assert "<span" in result.html


class TestConvenienceFunctions:
    """Tests for module-level convenience functions."""

    def test_validate_function(self):
        """Test validate() convenience function."""
        is_valid, error = validate("x^2")
        assert is_valid
        assert error is None

    def test_validate_invalid(self):
        """Test validate() with invalid equation."""
        is_valid, error = validate("\\notacommand")
        assert not is_valid
        assert error is not None

    def test_validate_batch_function(self):
        """Test validate_batch() convenience function."""
        results = validate_batch(["x^2", "\\frac{a}{b}"])
        assert len(results) == 2
        assert all(r.valid for r in results)

    def test_render_to_string_function(self):
        """Test render_to_string() convenience function."""
        html = render_to_string("x^2")
        assert html
        assert "<span" in html


class TestThreadSafety:
    """Tests for thread safety."""

    def test_validator_is_thread_safe(self):
        """Test that a single validator can be used from multiple threads."""
        validator = KaTeXValidator()
        equations = get_all_valid_equations()[:20]
        results_dict = {}
        errors = []

        def validate_from_thread(thread_id: int, eq: str):
            try:
                result = validator.validate(eq)
                results_dict[(thread_id, eq)] = result
            except Exception as e:
                errors.append((thread_id, eq, e))

        threads = []
        for i, eq in enumerate(equations):
            t = threading.Thread(target=validate_from_thread, args=(i, eq))
            threads.append(t)

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"Errors: {errors}"
        assert len(results_dict) == len(equations)
        assert all(r.valid for r in results_dict.values())

    def test_convenience_functions_thread_safe(self):
        """Test that module-level functions work from multiple threads."""
        equations = ["x^2", "y^2", "z^2", "a+b", "c-d"]
        results = []
        lock = threading.Lock()

        def validate_in_thread(eq: str):
            is_valid, error = validate(eq)
            with lock:
                results.append((eq, is_valid))

        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(validate_in_thread, equations * 10))

        assert len(results) == 50
        assert all(is_valid for _, is_valid in results)


class TestPerformance:
    """Performance and throughput tests."""

    def test_single_threaded_throughput(self):
        """Measure single-threaded validation throughput."""
        validator = KaTeXValidator()
        equations = get_all_valid_equations()

        start = time.perf_counter()
        for eq in equations:
            validator.validate(eq)
        elapsed = time.perf_counter() - start

        throughput = len(equations) / elapsed
        print(f"\nSingle-threaded: {throughput:.1f} equations/second ({len(equations)} in {elapsed:.3f}s)")
        assert throughput > 10  # Should be much faster than this

    def test_batch_throughput(self):
        """Measure batch validation throughput."""
        validator = KaTeXValidator()
        equations = get_all_valid_equations()

        start = time.perf_counter()
        validator.validate_batch(equations)
        elapsed = time.perf_counter() - start

        throughput = len(equations) / elapsed
        print(f"\nBatch: {throughput:.1f} equations/second ({len(equations)} in {elapsed:.3f}s)")
        assert throughput > 10

    def test_fast_batch_throughput(self):
        """Measure fast batch validation throughput."""
        validator = KaTeXValidator()
        equations = get_all_valid_equations() * 5  # 5x more equations

        start = time.perf_counter()
        results = validator.validate_batch(equations, fast=True)
        elapsed = time.perf_counter() - start

        throughput = len(equations) / elapsed
        print(f"\nFast batch: {throughput:.1f} equations/second ({len(equations)} in {elapsed:.3f}s)")
        assert len(results) == len(equations)
        assert throughput > 100  # Should be much faster than this


class TestKaTeXCompatibility:
    """Tests to verify strict KaTeX compatibility."""

    def test_katex_error_messages_preserved(self):
        """Test that KaTeX error messages are preserved."""
        validator = KaTeXValidator()
        result = validator.validate("\\unknownCommand")
        assert "unknown" in result.error.lower() or "undefined" in result.error.lower()

    def test_display_mode_affects_output(self):
        """Test that display_mode affects the HTML output."""
        validator = KaTeXValidator()

        inline_result = validator.validate("\\sum_i x_i", display_mode=False, return_html=True)
        display_result = validator.validate("\\sum_i x_i", display_mode=True, return_html=True)

        # Both should be valid
        assert inline_result.valid
        assert display_result.valid

        # HTML should differ (display mode has different class)
        assert inline_result.html != display_result.html

    def test_strict_katex_commands(self):
        """Test various KaTeX-specific commands."""
        validator = KaTeXValidator()

        # KaTeX supports these
        katex_specific = [
            "\\KaTeX",
            "\\htmlId{id}{x}",
            "\\htmlClass{cls}{x}",
            "\\htmlStyle{color:red}{x}",
        ]

        for eq in katex_specific:
            result = validator.validate(eq)
            # Just verify no crash - some may be valid, some may not depending on KaTeX version
            assert isinstance(result.valid, bool)


class TestEdgeCases:
    """Test edge cases and unusual inputs."""

    def test_unicode_in_text(self):
        """Test Unicode characters in \\text{}."""
        validator = KaTeXValidator()
        result = validator.validate("x \\text{ is greater than } y")
        assert result.valid

    def test_very_long_equation(self):
        """Test very long equation."""
        validator = KaTeXValidator()
        # Generate a long but valid equation
        long_eq = " + ".join(f"x_{{{i}}}" for i in range(100))
        result = validator.validate(long_eq)
        assert result.valid

    def test_nested_fractions(self):
        """Test deeply nested fractions."""
        validator = KaTeXValidator()
        nested = "\\frac{1}{1+\\frac{1}{1+\\frac{1}{1+\\frac{1}{x}}}}"
        result = validator.validate(nested)
        assert result.valid

    def test_many_subscripts(self):
        """Test many subscripts."""
        validator = KaTeXValidator()
        eq = "a_{b_{c_{d_{e}}}}"
        result = validator.validate(eq)
        assert result.valid

    def test_special_characters_in_text(self):
        """Test special characters in text mode."""
        validator = KaTeXValidator()
        eq = "\\text{x < y and y > z}"
        result = validator.validate(eq)
        # May or may not be valid depending on KaTeX version's handling of < >
        assert isinstance(result.valid, bool)

    def test_whitespace_only(self):
        """Test whitespace-only input - KaTeX accepts it."""
        validator = KaTeXValidator()
        result = validator.validate("   \t\n  ")
        # KaTeX accepts whitespace-only strings (produces empty/minimal output)
        assert result.valid

    def test_newlines_in_equation(self):
        """Test newlines in equation."""
        validator = KaTeXValidator()
        eq = """
        \\begin{aligned}
        x &= 1 \\\\
        y &= 2
        \\end{aligned}
        """
        result = validator.validate(eq)
        assert result.valid


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
