# Continuous Integration and Code Quality

DevForge uses GitHub Actions to check changes before they are merged into
`main`. The workflow is defined in
[`.github/workflows/ci.yml`](../.github/workflows/ci.yml).

## When it runs

- Every push to `main`.
- Every pull request targeting `main`.
- Manually, from the repository's **Actions** tab using **Run workflow**.

## Static checks and formatting

The dedicated quality job uses Ruff on Python 3.13. Ruff is installed only
through the optional development dependency group; it is not a runtime
dependency of DevForge.

The project configuration lives in `pyproject.toml`:

- Python 3.10 is the minimum syntax target.
- The maximum line length is 100 characters.
- Lint rules cover common Python errors, unused imports and names, and import
  ordering.
- Ruff formatting is checked in CI for files not listed in the temporary
  formatter exclusion list.

The initial formatting audit found 11 older Python files and four Markdown
documents with fenced Python examples that need normalization. Those paths
are explicitly excluded from the formatter check for now; they are not
silently treated as formatted. The roadmap item remains open until that
cleanup is complete. New and already-normalized Python files remain covered.

Run the same checks locally:

```bash
python -m pip install -e ".[dev]"
ruff check .
ruff format --check .
```

To apply safe formatting changes locally, run `ruff format .`, review the
result, and run `ruff check .` again. Ruff does not rewrite files during CI.

## Test matrix

The independent test job runs on Ubuntu with Python 3.10, 3.11, 3.12, 3.13,
and 3.14. Each version:

1. Installs DevForge in editable mode.
2. Runs `python -m unittest discover -s tests -v`.
3. Smoke-tests the installed `devforge` command, including sorting,
   searching, JSON inspection, and CSV inspection.

The matrix does not fail fast, so results from other Python versions remain
available if one version fails. New runs for the same pull request or branch
cancel older in-progress runs.

## Require CI before merging

A workflow does not automatically protect the `main` branch. To require
successful checks before merging, open repository **Settings → Branches**
(or branch rulesets), add a rule for `main`, enable pull-request reviews or
requirements as desired, and require the quality job plus the Python matrix
checks shown by GitHub.

This keeps branch-protection policy explicit rather than assuming that a
workflow file alone prevents direct pushes.
