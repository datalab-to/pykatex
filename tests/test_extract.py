"""Tests for pure-Python math extraction in pykatex._extract (exported as pykatex.extract)."""

from __future__ import annotations

import subprocess
import sys
import time

import pytest

import pykatex
from pykatex import Span, extract


def test_extract_does_not_import_quickjs_and_is_not_shadowed() -> None:
    assert callable(pykatex.extract)
    assert pykatex.extract is extract
    code = (
        "import sys, pykatex; "
        "assert 'quickjs' not in sys.modules and '_quickjs' not in sys.modules; "
        "assert len(pykatex.extract('$x^2$')) == 1; "
        "assert 'quickjs' not in sys.modules and '_quickjs' not in sys.modules"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_math_tags_and_html_unescape() -> None:
    html = (
        '<p>Inline <math>x &lt; y</math> and block '
        '<math display="block">\\begin{aligned} a &amp;= b \\\\ c &amp;= d \\end{aligned}</math></p>'
    )
    spans = extract(html)
    assert len(spans) == 2
    assert spans[0].tex == "x < y"
    assert spans[0].display is False
    assert spans[0].kind == "math_tag"
    assert spans[1].tex == r"\begin{aligned} a &= b \\ c &= d \end{aligned}"
    assert spans[1].display is True
    assert spans[1].kind == "math_tag"


def test_math_tag_edge_cases() -> None:
    html = (
        '<math-field>x^2</math-field>'
        '<math />'
        '<math data-display="block" title="display this">a</math >'
        '<math title="a > b" display="block">b</math>'
        '<math>x<!-- </math> -->+y</math>'
    )
    spans = extract(html)
    assert [(s.tex, s.display, s.kind) for s in spans] == [
        ("a", False, "math_tag"),
        ("b", True, "math_tag"),
        ("x<!-- </math> -->+y", False, "math_tag"),
    ]


def test_skip_mathml_xml_inside_math_tags() -> None:
    for body in (
        "<mrow><mi>x</mi></mrow>",
        "<mover><mi>x</mi><mo>^</mo></mover>",
        "<munder><mi>x</mi><mo>_</mo></munder>",
        "<mspace width='1em'/>",
        "<menclose notation='box'><mi>x</mi></menclose>",
        "<!-- comment --><mi>x</mi>",
    ):
        html = f'<math xmlns="http://www.w3.org/1998/Math/MathML">{body}</math>'
        assert extract(html) == [], f"should skip MathML: {body}"
    assert len(extract('<math><mrow><mi>x</mi></mrow></math>', skip_mathml=False)) == 1


def test_dollar_and_double_dollar_and_currency() -> None:
    text = (
        "It costs $5 or $10 total, and $x + y = z$ holds.\n"
        "The price is ($5.00), ($a = 1$) or $5$.\n"
        "Price $5 and `$HOME`.\n"
        "Also $\\$5 + x$ and display:\n"
        "$$\\int_0^1 x^2\\,dx$$\n"
        "And escaped \\$not math\\$ or $ not math $."
    )
    spans = extract(text)
    assert [(s.tex, s.display, s.kind) for s in spans] == [
        ("x + y = z", False, "dollar"),
        ("a = 1", False, "dollar"),
        ("5", False, "dollar"),
        (r"\$5 + x", False, "dollar"),
        (r"\int_0^1 x^2\,dx", True, "double_dollar"),
    ]


def test_crlf_fenced_code_and_blank_lines() -> None:
    fenced = "```\r\ncode\r\n```\r\nThen $x^2$ here"
    spans = extract(fenced)
    assert [(s.tex, s.display, s.kind) for s in spans] == [("x^2", False, "dollar")]
    assert fenced[spans[0].start : spans[0].end] == "$x^2$"

    # CRLF paragraph break must stop an inline $...$ span
    para = "Price $5\r\n\r\nThen $x^2$ here"
    spans2 = extract(para)
    assert [(s.tex, s.display) for s in spans2] == [("x^2", False)]


def test_escaped_backtick_does_not_open_inline_code() -> None:
    text = r"Literal \` backtick then $x^2$ and `code $y^2$` then $z^2$"
    spans = extract(text)
    assert [(s.tex, s.display) for s in spans] == [("x^2", False), ("z^2", False)]


def test_unclosed_double_dollar_and_triple_dollar() -> None:
    assert extract("Look at $$x + y$ done") == []
    assert extract("$$$x^2$$$") == []
    spans = extract("Unclosed $$x + y$ then $z^2$")
    assert [(s.tex, s.display) for s in spans] == [("z^2", False)]


def test_skip_markdown_code_and_html_comments() -> None:
    text = (
        "Code: `$x^2$` and ``$HOME/$USER`` and:\n"
        "```latex\n"
        "$$a + b$$\n"
        "\\begin{equation} c = d \\end{equation}\n"
        "```\n"
        "<!-- <math>ignored</math> $y^2$ -->\n"
        "Real math: $z^2$."
    )
    spans = extract(text)
    assert [(s.tex, s.display, s.kind) for s in spans] == [
        ("z^2", False, "dollar"),
    ]


def test_paren_and_bracket_delimiters() -> None:
    text = r"Inline \(a^2 + b^2\) and display \[\frac{1}{2}\] and escaped \\[not math]."
    spans = extract(text)
    assert [(s.tex, s.display, s.kind) for s in spans] == [
        ("a^2 + b^2", False, "paren"),
        (r"\frac{1}{2}", True, "bracket"),
    ]


def test_nested_same_name_environments_and_escaped_end() -> None:
    nested = r"\begin{pmatrix} 1 & \begin{pmatrix} 2 \\ 3 \end{pmatrix} \\ 4 & 5 \end{pmatrix}"
    spans = extract(f"Before {nested} after")
    assert len(spans) == 1
    assert spans[0].tex == nested
    assert spans[0].display is True

    escaped_end = r"\begin{align} a &= b \\end{align} \\ c &= d \end{align}"
    spans2 = extract(escaped_end)
    assert len(spans2) == 1
    assert spans2[0].tex == escaped_end


def test_bare_environments_not_duplicated_inside_delimiters() -> None:
    text = (
        "Wrapped:\n"
        r"$$\begin{aligned} a &= 1 \\ b &= 2 \end{aligned}$$"
        "\nBare:\n"
        r"\begin{equation} E = mc^2 \end{equation}"
        "\nNot math:\n"
        r"\begin{itemize}\item hi\end{itemize}"
    )
    spans = extract(text)
    assert [(s.tex, s.display, s.kind) for s in spans] == [
        (r"\begin{aligned} a &= 1 \\ b &= 2 \end{aligned}", True, "double_dollar"),
        (r"\begin{equation} E = mc^2 \end{equation}", True, "environment"),
    ]
    assert len(extract(text, include_environments=False)) == 1


def test_linear_time_on_adversarial_inputs() -> None:
    evil = (
        (r"\( " * 5000)
        + (r"\[ " * 5000)
        + ("$$ " * 5000)
        + ("<math> " * 5000)
        + ("\\" * 30_000)
        + ("` " * 10_000)
    )
    t0 = time.perf_counter()
    assert extract(evil) == []
    assert time.perf_counter() - t0 < 0.5


def test_offsets_match_source_slice() -> None:
    text = "Before $x^2$ middle \\[y^2\\] after <math>z^2</math>."
    spans = extract(text)
    assert [text[s.start : s.end] for s in spans] == [
        "$x^2$",
        r"\[y^2\]",
        "<math>z^2</math>",
    ]
    assert all(isinstance(s, Span) for s in spans)


def test_non_string_raises() -> None:
    with pytest.raises(TypeError):
        extract(None)  # type: ignore[arg-type]
