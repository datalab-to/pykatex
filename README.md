# PyKaTeX

Standalone Python wrapper for KaTeX via QuickJS (`quickjs-ng`), with no Node.js or npm dependency.

## Features

- Bundles KaTeX 0.19.1 (`katex.min.js`) and the `mhchem` chemistry extension (`\ce{...}`, `\pu{...}`);
- Exposes KaTeX's options (`display_mode`, `output`, `strict`, `trust`, `macros`, `throw_on_error`, `error_color`, `max_size`, `max_expand`, `leqno`, `fleqn`, `min_rule_thickness`, `color_is_text_color`) with KaTeX's own defaults;
- Captures `strict` mode warnings as structured `KaTeXWarning(code, message)` values;
- Returns parsed KaTeX AST nodes via `parse()` (`katex.__parse`);
- Scales across CPU cores with one thread-local QuickJS context per worker thread;
- Enforces per-call time, memory, and stack limits so pathological inputs cannot crash workers; and
- Includes a decoupled, pure-Python `extract` helper for pulling math spans out of Markdown, prose, and HTML without loading QuickJS.

## Install

```bash
pip install datalab-pykatex
```

The package is `datalab-pykatex` on PyPI (`pykatex` there is an unrelated project); import it as
`pykatex`.

## Quick Start

```python
import pykatex

# Render to HTML and/or MathML (KaTeX defaults: display_mode=False, output="htmlAndMathml")
mathml = pykatex.render(r"\frac{a}{b}", output="mathml", display_mode=True)

# Render and capture strict-mode warnings
res = pykatex.render(r"\htmlId{x}{a}", include_warnings=True, strict="warn")
print(res.output, res.warnings)

# Custom macros and mhchem chemistry extension
chem = pykatex.render(r"\ce{H2O}", output="mathml", mhchem=True)
custom = pykatex.render(r"\R \coloneq \vect{x}", macros={r"\R": r"\mathbb{R}", r"\coloneq": r"\coloneqq", r"\vect": r"\mathbf{#1}"})

# Parse into plain Python AST dicts
ast = pykatex.parse(r"x^2 + 1")

# Validate single or batched equations (with multi-thread scaling)
r = pykatex.check(r"\frac{a}{b}")
results = pykatex.check_batch([r"x^2", r"\badcmd"], parse_only=True, workers=4)

# Extract math spans from mixed text or HTML (pure Python, no JS loaded)
spans = pykatex.extract(r'<p>Inline <math>x &lt; y</math> and $$E = mc^2$$</p>')
```

## API

- `render(tex, *, options=None, limits=None, katex_js=None, include_warnings=False, **option_kwargs) -> str | RenderResult`;
- `parse(tex, *, options=None, limits=None, katex_js=None, **option_kwargs) -> list[dict]`;
- `check(tex, *, parse_only=False, options=None, limits=None, katex_js=None, **option_kwargs) -> CheckResult`;
- `check_batch(equations, *, parse_only=False, workers=1, chunk_size=None, executor=None, options=None, limits=None, katex_js=None, **option_kwargs) -> list[CheckResult]`;
- `version(*, katex_js=None) -> str`;
- `extract(text, *, unescape_html=True, include_environments=True, skip_mathml=True, skip_code=True) -> list[Span]`; and
- Legacy compatibility wrappers (`validate`, `validate_batch`, `render_to_string`, `KaTeXValidator`, `KaTeXPool`, `ValidationResult`) remain exported for existing callers.

## Testing and Benchmarks

```bash
uv run --extra dev pytest -v
uv run python benchmark.py --equations 2000 --workers 4
```
