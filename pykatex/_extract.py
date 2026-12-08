"""Pure-Python extractor for LaTeX math spans in mixed text, Markdown, and HTML.

Decoupled from QuickJS and KaTeX: importing this module loads no JavaScript
runtime. ``extract`` scans left-to-right in a single O(N) pass, skips HTML
comments and Markdown code blocks/spans, and returns non-overlapping ``Span``
values in source order.
"""

from __future__ import annotations

from dataclasses import dataclass
import html as _html
import re
from typing import Literal

SpanKind = Literal[
    "math_tag",
    "double_dollar",
    "dollar",
    "bracket",
    "paren",
    "environment",
]

MATH_ENVIRONMENTS: frozenset[str] = frozenset(
    (
        "equation",
        "equation*",
        "align",
        "align*",
        "alignat",
        "alignat*",
        "aligned",
        "alignedat",
        "gather",
        "gather*",
        "gathered",
        "multline",
        "multline*",
        "eqnarray",
        "eqnarray*",
        "displaymath",
        "flalign",
        "flalign*",
        "split",
        "cases",
        "dcases",
        "rcases",
        "drcases",
        "matrix",
        "pmatrix",
        "bmatrix",
        "Bmatrix",
        "vmatrix",
        "Vmatrix",
        "smallmatrix",
        "array",
        "subarray",
        "CD",
    )
)

_MATH_CLOSE_RE = re.compile(r"</math\s*>", re.I)
_MATH_OPEN_RE = re.compile(r"<math(?=(?:\s|/|>))", re.I)
_HTML_ATTR_RE = re.compile(
    r"""([A-Za-z_:][\w:.-]*)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?"""
)
_XML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_MATHML_INNER_RE = re.compile(
    r"^\s*<(?:semantics|mrow|mi|mn|mo|mfrac|msup|msub|msubsup|msqrt|mroot|mtable|"
    r"mtr|mtd|mtext|mstyle|merror|mover|munder|munderover|mspace|menclose|mpadded|"
    r"mphantom|mfenced|mmultiscripts|mprescripts|none|ms|mglyph|maction|mlabeledtr|"
    r"annotation(?:-xml)?)\b",
    re.I,
)
_ENV_OPEN_RE = re.compile(r"\\begin\{(?P<name>[A-Za-z]+\*?)\}")
_BLANK_LINE_RE = re.compile(r"\r?\n[ \t]*\r?\n")
_FENCE_OPEN_RE = re.compile(r"([ \t]{0,3})(`{3,}|~{3,})")


@dataclass(frozen=True, slots=True)
class Span:
    """A single math span extracted from mixed text or HTML."""

    tex: str
    display: bool
    kind: SpanKind
    start: int
    end: int


def _escaped(s: str, pos: int) -> bool:
    """Whether ``s[pos]`` is preceded by an odd number of backslashes."""
    n = 0
    i = pos - 1
    while i >= 0 and s[i] == "\\":
        n += 1
        i -= 1
    return (n & 1) == 1


def _find_unescaped(s: str, token: str, start: int) -> int:
    i = start
    while True:
        j = s.find(token, i)
        if j < 0:
            return -1
        if not _escaped(s, j):
            return j
        i = j + 1


def _scan_open_tag(s: str, pos: int) -> tuple[int, str, bool] | None:
    """Scan an HTML opening tag starting at ``pos`` (after ``<math``).

    Returns ``(tag_end, attrs, self_closing)`` respecting quoted ``>``.
    """
    n = len(s)
    i = pos + 5
    quote: str | None = None
    while i < n:
        ch = s[i]
        if quote is not None:
            if ch == quote:
                quote = None
        elif ch in ('"', "'"):
            quote = ch
        elif ch == ">":
            attrs = s[pos + 5 : i]
            stripped = attrs.rstrip()
            self_closing = stripped.endswith("/")
            if self_closing:
                attrs = stripped[:-1]
            return i + 1, attrs, self_closing
        i += 1
    return None


def _is_display_math_tag(attrs: str) -> bool:
    for m in _HTML_ATTR_RE.finditer(attrs):
        if m.group(1).lower() == "display":
            val = (
                m.group(2)
                if m.group(2) is not None
                else (m.group(3) if m.group(3) is not None else m.group(4))
            )
            return val is None or val.lower() == "block"
    return False


def _is_mathml_body(body: str) -> bool:
    cleaned = _XML_COMMENT_RE.sub("", body)
    return _MATHML_INNER_RE.match(cleaned) is not None


def _match_math_tag(
    s: str, pos: int, no_close: set[str]
) -> tuple[int, str | None, bool] | None:
    """Match ``<math ...>...</math>`` handling self-closing, comments, and nesting."""
    opened = _scan_open_tag(s, pos)
    if opened is None:
        return None
    body_start, attrs, self_closing = opened
    if self_closing:
        return body_start, None, False
    if "math_tag" in no_close:
        return None

    depth = 1
    i = body_start
    while depth > 0:
        close_m = _MATH_CLOSE_RE.search(s, i)
        if close_m is None:
            no_close.add("math_tag")
            return None
        comment_pos = s.find("<!--", i, close_m.start())
        open_m = _MATH_OPEN_RE.search(s, i, close_m.start())
        if comment_pos >= 0 and (open_m is None or comment_pos < open_m.start()):
            comment_end = s.find("-->", comment_pos + 4)
            if comment_end < 0:
                no_close.add("math_tag")
                return None
            i = comment_end + 3
            continue
        if open_m is not None:
            inner = _scan_open_tag(s, open_m.start())
            if inner is not None:
                i = inner[0]
                if not inner[2]:
                    depth += 1
                continue
        depth -= 1
        if depth == 0:
            body = s[body_start : close_m.start()]
            return close_m.end(), body, _is_display_math_tag(attrs)
        i = close_m.end()
    return None


def _skip_inline_code(s: str, pos: int, no_close: set[str]) -> int | None:
    """Skip a CommonMark inline code span starting at ``pos``."""
    n = len(s)
    j = pos
    while j < n and s[j] == "`":
        j += 1
    ticks = j - pos
    key = f"code:{ticks}"
    if key in no_close:
        return None
    i = j
    while i < n:
        k = s.find("`", i)
        if k < 0:
            no_close.add(key)
            return None
        end = k
        while end < n and s[end] == "`":
            end += 1
        if end - k == ticks:
            return end
        i = end
    no_close.add(key)
    return None


def _match_dollar(
    s: str, pos: int, skip_code: bool, no_close: set[str]
) -> tuple[int, str] | None:
    """Match an inline ``$...$`` span starting at ``pos`` using currency-safe rules."""
    n = len(s)
    if pos + 1 >= n or s[pos + 1] in (" ", "\t", "\n", "\r", "$"):
        return None
    cur = pos + 1
    while True:
        j = _find_unescaped(s, "$", cur)
        if j < 0:
            return None
        if skip_code:
            tick = _find_unescaped(s, "`", cur)
            if 0 <= tick < j:
                code_end = _skip_inline_code(s, tick, no_close)
                if code_end is not None:
                    cur = code_end
                    continue
                end_ticks = tick
                while end_ticks < n and s[end_ticks] == "`":
                    end_ticks += 1
                cur = end_ticks
                continue
        break
    if j + 1 < n and s[j + 1] == "$":
        return None
    if s[j - 1] in (" ", "\t", "\n", "\r"):
        return None
    if j + 1 < n and s[j + 1].isdigit():
        return None
    # Note: `$` immediately after `(` followed by math text (e.g. `($5.00), ($x$)`)
    # is an opening delimiter, not the close of an earlier `$5.00`.
    if s[j - 1] == "(" and j + 1 < n and s[j + 1] not in " \t\n\r),.;:!?":
        return None
    body = s[pos + 1 : j]
    if _BLANK_LINE_RE.search(body):
        return None
    return j + 1, body


def _match_environment(
    s: str, open_end: int, name: str, no_close: set[str]
) -> int | None:
    """Find matching unescaped ``\\end{name}`` accounting for nested same-name envs."""
    key = f"env:{name}"
    if key in no_close:
        return None
    open_tok = f"\\begin{{{name}}}"
    close_tok = f"\\end{{{name}}}"
    depth = 1
    i = open_end
    while depth > 0:
        close_pos = _find_unescaped(s, close_tok, i)
        if close_pos < 0:
            no_close.add(key)
            return None
        next_open = _find_unescaped(s, open_tok, i)
        if 0 <= next_open < close_pos:
            depth += 1
            i = next_open + len(open_tok)
        else:
            depth -= 1
            i = close_pos + len(close_tok)
    return i


def _skip_fenced_code(s: str, pos: int) -> int | None:
    """Skip a Markdown fenced code block starting at ``pos`` (at line start)."""
    m = _FENCE_OPEN_RE.match(s, pos)
    if m is None:
        return None
    fence = m.group(2)
    ch, count = fence[0], len(fence)
    # Note: CommonMark forbids backticks in the info string of a backtick fence.
    nl = s.find("\n", m.end())
    if nl < 0:
        return len(s)
    if ch == "`" and "`" in s[m.end() : nl]:
        return None
    close_re = re.compile(rf"^[ \t]{{0,3}}{re.escape(ch)}{{{count},}}[ \t]*\r?$", re.M)
    close_m = close_re.search(s, nl + 1)
    if close_m is None:
        return len(s)
    end_nl = s.find("\n", close_m.end())
    return len(s) if end_nl < 0 else end_nl + 1


def extract(
    text: str,
    *,
    unescape_html: bool = True,
    include_environments: bool = True,
    skip_mathml: bool = True,
    skip_code: bool = True,
) -> list[Span]:
    """Extract math expressions from mixed prose, Markdown, or HTML.

    Recognizes ``<math>...</math>`` (including ``display="block"``), ``$$...$$``,
    ``$...$``, ``\\[...\\]``, ``\\(...\\)``, and bare top-level LaTeX math
    environments (such as ``\\begin{align}...\\end{align}``). Skips HTML
    comments and, by default, Markdown code blocks and inline code spans.

    Args:
        text: Input document string.
        unescape_html: Decode HTML entities (e.g. ``&amp;``, ``&lt;``) inside
            ``<math>`` tags.
        include_environments: Also extract bare top-level math environments.
        skip_mathml: Skip ``<math>`` tags whose body is already MathML XML.
        skip_code: Skip Markdown fenced code blocks and inline code spans.

    Returns:
        Non-overlapping ``Span`` objects in source order.
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, got {type(text).__name__}")

    out: list[Span] = []
    no_close: set[str] = set()
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]

        if skip_code:
            if (i == 0 or text[i - 1] == "\n") and ch in ("`", "~", " ", "\t"):
                end = _skip_fenced_code(text, i)
                if end is not None:
                    i = end
                    continue
            if ch == "`":
                end = _skip_inline_code(text, i, no_close)
                if end is not None:
                    i = end
                    continue
                while i < n and text[i] == "`":
                    i += 1
                continue

        if ch == "\\":
            # Note: consume full backslash runs in O(run) so long runs never
            # trigger O(N^2) lookbacks. Even pairs are literal `\\`; an odd run
            # leaves only the final backslash active for `\[`, `\(`, `\begin`,
            # or escaping the following `$` / `` ` ``.
            end_bs = i + 1
            while end_bs < n and text[end_bs] == "\\":
                end_bs += 1
            if ((end_bs - i) & 1) == 0:
                i = end_bs
                continue
            i = end_bs - 1
            if i + 1 >= n:
                break
            nxt = text[i + 1]
            if nxt == "[":
                if "bracket" not in no_close:
                    end = _find_unescaped(text, "\\]", i + 2)
                    if end >= 0:
                        tex = text[i + 2 : end].strip()
                        if tex:
                            out.append(Span(tex, True, "bracket", i, end + 2))
                        i = end + 2
                        continue
                    no_close.add("bracket")
                i += 2
                continue
            if nxt == "(":
                if "paren" not in no_close:
                    end = _find_unescaped(text, "\\)", i + 2)
                    if end >= 0:
                        tex = text[i + 2 : end].strip()
                        if tex:
                            out.append(Span(tex, False, "paren", i, end + 2))
                        i = end + 2
                        continue
                    no_close.add("paren")
                i += 2
                continue
            if include_environments and nxt == "b":
                m = _ENV_OPEN_RE.match(text, i)
                if m is not None and (name := m.group("name")) in MATH_ENVIRONMENTS:
                    stop = _match_environment(text, m.end(), name, no_close)
                    if stop is not None:
                        out.append(Span(text[i:stop].strip(), True, "environment", i, stop))
                        i = stop
                        continue
                    i = m.end()
                    continue
            if nxt in ("$", "`"):
                i += 2
                continue
            i += 1
            continue

        if ch == "<":
            if text.startswith("<!--", i):
                end = text.find("-->", i + 4)
                i = n if end < 0 else end + 3
                continue
            if _MATH_OPEN_RE.match(text, i) is not None:
                matched = _match_math_tag(text, i, no_close)
                if matched is not None:
                    stop, body, display = matched
                    if body is not None and not (skip_mathml and _is_mathml_body(body)):
                        tex = _html.unescape(body).strip() if unescape_html else body.strip()
                        if tex:
                            out.append(Span(tex, display, "math_tag", i, stop))
                    i = stop
                    continue

        if ch == "$":
            run = 1
            while i + run < n and text[i + run] == "$":
                run += 1
            if run >= 3:
                # Note: runs of 3+ `$` are not standard math delimiters.
                i += run
                continue
            if run == 2:
                if "double_dollar" not in no_close:
                    end = _find_unescaped(text, "$$", i + 2)
                    if end >= 0:
                        tex = text[i + 2 : end].strip()
                        if tex:
                            out.append(Span(tex, True, "double_dollar", i, end + 2))
                        i = end + 2
                        continue
                    no_close.add("double_dollar")
                # Note: advance past both `$` so an unclosed `$$` never falls
                # through and parses its second `$` as inline math.
                i += 2
                continue
            matched_dollar = _match_dollar(text, i, skip_code, no_close)
            if matched_dollar is not None:
                stop, body = matched_dollar
                tex = body.strip()
                if tex:
                    out.append(Span(tex, False, "dollar", i, stop))
                i = stop
                continue

        i += 1

    return out
