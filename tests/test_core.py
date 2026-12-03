"""Tests for the core pykatex API: render, parse, check, check_batch, Options, Limits."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import math
import multiprocessing
from pathlib import Path
import sys
import time

import pytest

from pykatex import (
    BundleError,
    CheckResult,
    KaTeXError,
    KaTeXPool,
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
from pykatex import _runtime
from tests.equations import get_all_invalid_equations, get_all_valid_equations


def _mp_worker(eq: str) -> tuple[bool, str | None]:
    r = check(eq, display_mode=True)
    return r.valid, r.error


def _fork_worker(q: multiprocessing.Queue) -> None:
    r = check(r"\frac{a}{b}", display_mode=True)
    # Verify parent-PID contexts were evicted on fork
    q.put((r.valid, len(_runtime._slots())))


class TestVersionAndDefaults:
    def test_version_is_0_19_1(self) -> None:
        assert version() == "0.19.1"

    def test_custom_katex_js_path_and_missing(self, tmp_path: Path) -> None:
        assert version(katex_js=_runtime.DEFAULT_KATEX_JS) == "0.19.1"
        with pytest.raises(FileNotFoundError):
            version(katex_js="/nonexistent/katex.min.js")

        bad_syntax = tmp_path / "bad_syntax.js"
        bad_syntax.write_text("function ( {", encoding="utf-8")
        with pytest.raises(BundleError):
            check("x^2", katex_js=bad_syntax)
        with pytest.raises(BundleError):
            check_batch(["x^2", "y^2"], katex_js=bad_syntax)

        wrong_bundle = tmp_path / "not_katex.js"
        wrong_bundle.write_text("var foo = 123;", encoding="utf-8")
        with pytest.raises(BundleError):
            render("x^2", katex_js=wrong_bundle)
        with pytest.raises(BundleError):
            check("x^2", katex_js=wrong_bundle)

    def test_katex_defaults_match_katex_js(self) -> None:
        out = render(r"x^2")
        assert "katex-html" in out
        assert "katex-mathml" in out
        assert "katex-display" not in out

        # \begin{equation} requires displayMode=True in KaTeX
        assert not check(r"\begin{equation}x = 1\end{equation}").valid
        assert check(r"\begin{equation}x = 1\end{equation}", display_mode=True).valid

    def test_katex_warning_does_not_shadow_builtin(self) -> None:
        import pykatex

        assert not hasattr(pykatex, "Warning")
        assert pykatex.KaTeXWarning is KaTeXWarning


class TestRender:
    def test_output_modes(self) -> None:
        html_only = render(r"\frac{a}{b}", output="html")
        assert "katex-html" in html_only
        assert "katex-mathml" not in html_only

        mathml_only = render(r"\frac{a}{b}", output="mathml")
        assert "<math" in mathml_only
        assert "katex-html" not in mathml_only

        both = render(r"\frac{a}{b}", output="htmlAndMathml")
        assert "katex-html" in both
        assert "katex-mathml" in both

    def test_display_mode_and_layout_options(self) -> None:
        inline = render(r"\sum_i x_i", display_mode=False, output="html")
        display = render(r"\sum_i x_i", display_mode=True, output="html")
        assert "katex-display" not in inline
        assert "katex-display" in display

        fleqn_out = render(r"x = 1", display_mode=True, fleqn=True, output="html")
        assert "fleqn" in fleqn_out

        leqno_out = render(r"x = 1 \tag{1}", display_mode=True, leqno=True, output="html")
        assert "leqno" in leqno_out

        thick = render(r"\frac{a}{b}", output="html", min_rule_thickness=0.2)
        assert "border-bottom-width:0.2em" in thick

        clamped = render(r"\rule{100em}{1em}", output="html", max_size=5.0)
        assert "width:5em" in clamped

    def test_color_is_text_color(self) -> None:
        # With color_is_text_color=True, \color{red} requires a second argument
        assert check(r"\color{red}", color_is_text_color=False).valid
        assert not check(r"\color{red}", color_is_text_color=True).valid
        assert check(r"\color{red}{x}", color_is_text_color=True).valid
        assert len(parse(r"\color{red}{x}", color_is_text_color=True)) == 1
        assert [
            r.valid
            for r in check_batch([r"\color{red}", r"\color{red}{x}"], color_is_text_color=True)
        ] == [False, True]

    def test_include_warnings(self) -> None:
        res = render("x\u200by", include_warnings=True, strict="warn")
        assert isinstance(res, RenderResult)
        assert res.output
        assert len(res.warnings) >= 1
        assert isinstance(res.warnings[0], KaTeXWarning)
        assert res.warnings[0].code == "unknownSymbol"

    def test_throw_on_error_false(self) -> None:
        out = render(r"\notacommand", throw_on_error=False, error_color="#123456")
        assert "#123456" in out
        assert "notacommand" in out

    def test_invalid_raises_katex_error(self) -> None:
        with pytest.raises(KaTeXError) as exc_info:
            render(r"\notacommand")
        assert exc_info.value.tex == r"\notacommand"
        assert "notacommand" in str(exc_info.value)

    def test_options_object_with_kwarg_override(self) -> None:
        opts = Options(display_mode=True, output="mathml", strict="ignore")
        out = render(r"\begin{equation}x=1\end{equation}", options=opts)
        assert "<math" in out
        assert "katex-html" not in out

        html_out = render(r"\begin{equation}x=1\end{equation}", options=opts, output="html")
        assert "katex-html" in html_out
        assert "katex-display" in html_out

    def test_trust_option(self) -> None:
        untrusted = render(r"\htmlId{myid}{x}", output="html", strict="ignore", trust=False)
        trusted = render(r"\htmlId{myid}{x}", output="html", strict="ignore", trust=True)
        assert 'id="myid"' not in untrusted
        assert 'id="myid"' in trusted

    def test_lone_unicode_surrogate_does_not_crash_bridge(self) -> None:
        res = check("x + \ud800", strict="warn")
        assert not res.valid
        assert res.error is not None
        assert "KaTeX parse error" in res.error
        # Context stays healthy after lone surrogate
        assert check("x^2").valid

    def test_non_string_raises_type_error(self) -> None:
        with pytest.raises(TypeError):
            render(123)  # type: ignore[arg-type]


class TestMacrosAndExtensions:
    def test_custom_macros(self) -> None:
        macros = {
            r"\R": r"\mathbb{R}",
            r"\vect": r"\mathbf{#1}",
            r"\coloneq": r"\coloneqq",
            "ℝ": r"\TextOrMath{R}{\mathbb{R}}",
        }
        out = render(r"\vect{v} \in \R \coloneq ℝ", output="mathml", macros=macros)
        assert "<math" in out
        assert "katex-error" not in out

    def test_macros_do_not_leak_between_calls(self) -> None:
        assert check(r"\gdef\tmpMacro{x}\tmpMacro").valid
        assert not check(r"\tmpMacro").valid

        macros = {r"\A": "a"}
        assert check(r"\gdef\B{b}\A + \B", macros=macros).valid
        assert not check(r"\B", macros=macros).valid
        assert macros == {r"\A": "a"}

    def test_mhchem_extension(self) -> None:
        assert not check(r"\ce{H2O}").valid
        res = check(r"\ce{H2O}", mhchem=True)
        assert res.valid
        mathml = render(r"\ce{CO2 + C -> 2 CO}", output="mathml", mhchem=True)
        assert "<math" in mathml
        assert "CO" in mathml

    def test_max_expand(self) -> None:
        res = check(r"\def\a{\a}\a", max_expand=50)
        assert not res.valid
        assert res.error is not None
        assert "maxExpand" in res.error


class TestValidationAndLimits:
    def test_strict_modes(self) -> None:
        eq = r"\htmlId{id}{x}"

        r_ignore = check(eq, strict="ignore")
        assert r_ignore.valid
        assert r_ignore.warnings == ()

        r_warn = check(eq, strict="warn")
        assert r_warn.valid
        assert any(w.code == "htmlExtension" for w in r_warn.warnings)

        r_error = check(eq, strict="error")
        assert not r_error.valid
        assert r_error.error is not None
        assert any(w.code == "htmlExtension" for w in r_error.warnings)

        assert not check(eq, strict=True).valid
        assert check(eq, strict=False).valid
        assert check(eq, strict=False).warnings == ()

    def test_invalid_options_and_limits_rejected(self) -> None:
        with pytest.raises(ValueError):
            Options(output="svg")  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            Options(strict="loud")  # type: ignore[arg-type]
        for bad in (float("nan"), float("inf"), float("-inf"), -1.0, True):
            with pytest.raises(ValueError):
                Options(max_size=bad)  # type: ignore[arg-type]
            with pytest.raises(ValueError):
                Options(min_rule_thickness=bad)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            Options(max_expand=True)  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            Options(macros={r"\x": 1})  # type: ignore[dict-item]
        for bad_lim in (0, -5, True, float("nan"), float("inf"), 1.5):
            with pytest.raises(ValueError):
                Limits(time_limit_ms=bad_lim)  # type: ignore[arg-type]
            with pytest.raises(ValueError):
                Limits(memory_limit_mb=bad_lim)  # type: ignore[arg-type]
            with pytest.raises(ValueError):
                Limits(max_stack_kb=bad_lim)  # type: ignore[arg-type]

    def test_tight_limits_on_cold_thread_never_raise_raw_quickjs_error(self) -> None:
        _runtime.reset()
        # Tight time_limit_ms (5 ms) still initializes KaTeX cleanly and runs
        assert check("x^2", limits=Limits(time_limit_ms=5)).valid

        # Impossibly tight memory / stack limits return CheckResult(valid=False),
        # never leaking raw _quickjs exceptions
        _runtime.reset()
        r_mem = check(r"\frac{a}{b}", limits=Limits(memory_limit_mb=1))
        assert isinstance(r_mem, CheckResult)

        _runtime.reset()
        r_stack = check("{" * 500 + "x" + "}" * 500, limits=Limits(max_stack_kb=16))
        assert not r_stack.valid
        assert r_stack.error is not None

        # Next normal call recovers cleanly
        assert check(r"\frac{a}{b}").valid

    def test_check_batch_rejects_bare_string(self) -> None:
        with pytest.raises(TypeError):
            check_batch("x^2")
        with pytest.raises(TypeError):
            check_batch(b"x^2")  # type: ignore[arg-type]


class TestParse:
    def test_parse_returns_clean_ast_without_lexer(self) -> None:
        ast = parse(r"\frac{x^2}{y} + 1", display_mode=True)
        assert isinstance(ast, list)
        assert len(ast) == 3
        assert ast[0]["type"] == "genfrac"
        assert ast[0]["numer"]["type"] == "ordgroup"
        loc = ast[0]["numer"]["loc"]
        assert "start" in loc and "end" in loc
        assert "lexer" not in loc

    def test_parse_invalid_raises_katex_error(self) -> None:
        with pytest.raises(KaTeXError) as exc_info:
            parse(r"\frac{1}")
        assert exc_info.value.tex == r"\frac{1}"

    def test_parse_with_macros_and_mhchem(self) -> None:
        ast = parse(r"\R", macros={r"\R": r"\mathbb{R}"})
        assert len(ast) == 1
        assert ast[0]["type"] == "font"

        chem = parse(r"\ce{H2O}", mhchem=True)
        assert len(chem) >= 1


class TestCheckAndBatch:
    def test_check_valid_and_invalid(self) -> None:
        for eq in get_all_valid_equations():
            r = check(eq, display_mode=True, strict="ignore")
            assert r.valid, f"expected valid for {eq!r}: {r.error}"
        for eq in get_all_invalid_equations():
            r = check(eq, display_mode=True, strict="ignore")
            assert not r.valid, f"expected invalid for {eq!r}"
            assert r.error is not None

    def test_check_batch_preserves_order_and_modes(self) -> None:
        eqs = ["x^2", r"\notacommand", r"\frac{a}{b}", r"\begin{matrix}"]
        r_full = check_batch(eqs, parse_only=False)
        r_fast = check_batch(eqs, parse_only=True)
        assert [r.valid for r in r_full] == [True, False, True, False]
        assert [r.valid for r in r_fast] == [True, False, True, False]
        assert [r.tex for r in r_full] == eqs
        assert check_batch([]) == []

    def test_check_batch_tight_per_equation_limit_does_not_abort_healthy_chunk(self) -> None:
        eqs = get_all_valid_equations()[:100]
        res = check_batch(
            eqs,
            display_mode=True,
            strict="ignore",
            limits=Limits(time_limit_ms=5),
        )
        assert all(r.valid for r in res)

    def test_check_batch_multi_threaded_correctness(self) -> None:
        eqs = (get_all_valid_equations() + get_all_invalid_equations()) * 3
        seq = check_batch(eqs, workers=1, display_mode=True, strict="ignore")
        par = check_batch(eqs, workers=4, chunk_size=50, display_mode=True, strict="ignore")
        assert [(r.tex, r.valid) for r in seq] == [(r.tex, r.valid) for r in par]

    def test_check_batch_real_multi_core_scaling(self) -> None:
        eqs = (get_all_valid_equations() * 8)[:2000]
        check("x^2")

        t0 = time.perf_counter()
        r1 = check_batch(eqs, parse_only=True, workers=1, display_mode=True, strict="ignore")
        t1 = time.perf_counter() - t0

        t0 = time.perf_counter()
        r4 = check_batch(eqs, parse_only=True, workers=4, display_mode=True, strict="ignore")
        t4 = time.perf_counter() - t0

        assert all(r.valid for r in r1)
        assert all(r.valid for r in r4)
        assert len(r1) == len(r4) == len(eqs)
        assert t4 < t1 * 1.1

    def test_safety_limits_isolate_pathological_inputs(self) -> None:
        deep_braces = "{" * 5000 + "x" + "}" * 5000
        deep_dots = r"\dots" * 5000
        deep_sqrt = r"\sqrt{" * 5000 + "x" + "}" * 5000

        for bad in (deep_braces, deep_dots, deep_sqrt):
            res = check(bad, limits=Limits(max_stack_kb=256))
            assert not res.valid
            assert res.error is not None

        assert check("x^2 + y^2").valid

        batch = ["x^2", deep_braces, r"\frac{a}{b}", deep_dots, "E = mc^2"]
        results = check_batch(batch, limits=Limits(max_stack_kb=256))
        assert [r.valid for r in results] == [True, False, True, False, True]

    def test_concurrent_external_threads(self) -> None:
        eqs = [f"x_{{{i}}} + \\frac{{{i}}}{{2}}" for i in range(100)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda e: check(e, display_mode=True), eqs))
        assert all(r.valid for r in results)

    def test_check_batch_reusable_executor(self) -> None:
        eqs = [r"x^2", r"\frac{a}{b}", r"\notacommand", r"E = mc^2"] * 8
        with ThreadPoolExecutor(max_workers=4) as pool:
            r1 = check_batch(eqs, executor=pool, chunk_size=4)
            r2 = check_batch(eqs, executor=pool, chunk_size=4, parse_only=True)
        assert [r.valid for r in r1] == [True, True, False, True] * 8
        assert [r.valid for r in r2] == [True, True, False, True] * 8

    def test_multiprocessing_spawn_and_fork_safety(self) -> None:
        assert check("x^2").valid
        ctx = multiprocessing.get_context("spawn")
        with ctx.Pool(2) as pool:
            res = pool.map(_mp_worker, ["x^2", r"\frac{a}{b}", r"\badcmd"])
        assert [v for v, _ in res] == [True, True, False]

        if "fork" in multiprocessing.get_all_start_methods() and sys.platform != "win32":
            fork_ctx = multiprocessing.get_context("fork")
            q: multiprocessing.Queue = fork_ctx.Queue()
            # Hold _source_lock across fork to verify at-fork resets it in the child
            with _runtime._source_lock:
                p = fork_ctx.Process(target=_fork_worker, args=(q,))
                p.start()
            p.join(timeout=10)
            assert p.exitcode == 0
            valid, slot_count = q.get(timeout=5)
            assert valid is True
            assert slot_count == 1


class TestLegacyCompat:
    def test_validator_module_path_and_katex_pool(self) -> None:
        from pykatex.validator import KaTeXPool as ValidatorPool

        assert ValidatorPool is KaTeXPool
        eqs = ["x^2", r"\frac{a}{b}", r"\notacommand"]
        with KaTeXPool(num_workers=2) as pool:
            r1 = pool.validate_batch(eqs)
            r2 = list(pool.validate_iter(eqs))
        assert [r.valid for r in r1] == [True, True, False]
        assert sorted(r.valid for r in r2) == [False, True, True]
