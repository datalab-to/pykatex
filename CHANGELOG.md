# Changelog

## 0.2.1 - 2026-12-17

- Published to PyPI as `datalab-pykatex` (`pip install datalab-pykatex`); the import name is still
  `pykatex`. The PyPI name `pykatex` belongs to an unrelated project.

## 0.2.0 - 2026-12-08

- Switched from archived `quickjs` to `quickjs-ng>=0.18.0` and upgraded bundled KaTeX to 0.19.1 with `mhchem` support (`\ce{...}`, `\pu{...}`);
- Added a standalone API (`Options`, `Limits`, `render`, `parse`, `check`, `check_batch`, `version`) backed by thread-local QuickJS contexts with fork safety and per-call time, memory, and stack limits (512 KB default stack so nested expressions pass on Windows);
- Added `pykatex.extract` and `Span` for pure-Python O(N) math span extraction; and
- Kept backward-compatible shims for `validate`, `validate_batch`, `render_to_string`, `KaTeXValidator`, `KaTeXPool`, and `ValidationResult`.

## 0.1.0 - 2026-02-05

- First version: validates KaTeX equations with the KaTeX JavaScript library running in QuickJS,
  with `validate`, `validate_batch`, a parse-only fast mode, and `render_to_string` for HTML output.
