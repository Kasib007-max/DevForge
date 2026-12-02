# Continuous Integration

DevForge uses GitHub Actions to check changes before they are merged into
`main`.

The workflow is defined in
[`.github/workflows/ci.yml`](../.github/workflows/ci.yml).

## When it runs

- Every push to `main`.
- Every pull request targeting `main`.
- Manually, from the repository's **Actions** tab using **Run workflow**.

Pull-request runs use the pull request's proposed code. A failed check therefore
appears before the change is merged.

## What CI checks

The workflow runs on Ubuntu with Python 3.10, 3.11, 3.12, 3.13, and 3.14.
Each version runs the same independent checks:

1. Install DevForge in editable mode from `pyproject.toml`.
2. Run the complete standard-library unit-test suite:
   `python -m unittest discover -s tests -v`.
3. Smoke-test the installed `devforge` command, including sorting, searching,
   JSON inspection, and CSV inspection.

The matrix does not fail fast: results from the other Python versions remain
available if one version fails. New runs for the same pull request or branch
cancel older in-progress runs to avoid wasting runner time.

## Run the same checks locally

From the repository root, use:

```bash
python -m pip install -e .
python -m unittest discover -s tests -v

devforge --help
devforge sort 3 1 2
devforge search 2 1 2 3
devforge inspect-json sample.json
devforge inspect-csv sample.csv
```

The JSON and CSV commands expect paths to files that exist on your machine.
The test suite and runtime package use only the Python standard library.

## Require CI before merging

Adding the workflow does not automatically protect the `main` branch. To
require successful checks before merging, open the repository's **Settings →
Branches** (or its branch rulesets), add a rule for `main`, enable the
require-pull-request and require-status-checks options, then select the Python
matrix checks shown by GitHub after the first workflow run.

This keeps branch-protection policy explicit and avoids silently assuming that
a workflow file alone prevents direct pushes.
