# pykatex

A standalone Python wrapper for KaTeX that runs it in QuickJS (`quickjs-ng`), with no Node.js or
npm. It renders, parses and validates LaTeX math, and extracts math spans from text. It isn't on
PyPI (the name belongs to another project): install from a tag with
`pip install git+https://github.com/datalab-to/pykatex@v<version>`. User documentation: the
README.

## Layout

| Path | What it is |
| --- | --- |
| `pykatex/core.py` | The API: `Options`, `Limits`, `render`, `parse`, `check`, `check_batch`, `version` |
| `pykatex/_runtime.py` | Thread-local QuickJS contexts hosting KaTeX, with fork safety and per-call limits |
| `pykatex/_extract.py` | `extract`: pure-Python math span extraction, no QuickJS |
| `pykatex/_compat.py`, `pykatex/validator.py` | Shims for the 0.1 API (`validate`, `KaTeXValidator`, ...) |
| `pykatex/assets/` | The bundled KaTeX and `mhchem` builds and their license |
| `tests/` | CPU tests for the API, the extractor and the legacy shims; `equations.py` holds test equations |
| `benchmark.py` | Throughput across modes and worker counts |

## Setup and checks

```bash
uv sync --frozen --extra dev     # what CI installs
uv run pytest                    # what CI runs on every PR
uv run python benchmark.py --equations 2000 --workers 4
```

## Rules

- Follow the [org guide](https://github.com/datalab-to/.github/blob/main/CONTRIBUTING.md). Write
  PR descriptions with the headings in the PR template.
- Title PRs as Conventional Commits, `<type>(<scope>): <description>`; the guide lists the types.
  Add a scope naming the part of the repo you changed, usually a package or top-level folder
  (`fix(cli): ...`); leave it out only when no single part fits. PRs are squash-merged, so the
  title becomes the commit message.
- Keep each PR to one change. Match the patterns and tests near the code you change, and don't
  reformat unrelated files.
- Run the smallest relevant checks first, and say in the PR which checks you didn't run and why.
- Don't bump the version or edit `CHANGELOG.md` unless a maintainer asks: merging a version bump
  tags a release. When asked, load the `release` skill.
- When you change the Python API or an output format, update the README to match. Keep the legacy
  shims working for existing callers.
- When you update the bundled KaTeX in `pykatex/assets/`, update the KaTeX version in the README.
- Don't commit API keys or sample documents you don't have the rights to share.

## Skills

Skills live in `.agents/skills/`; `.claude/skills` is a link to the same folder.

- `release`: bump the version and write the changelog section.
