# Test coverage

DevForge measures test coverage with [coverage.py](https://coverage.readthedocs.io/).
Coverage is a development-only tool; it is not installed for normal users.

## Run locally

Install the optional development dependencies and execute the full test suite
under coverage:

```bash
python -m pip install -e ".[dev]"
coverage run -m unittest discover -s tests -v
coverage report --show-missing
coverage xml
```

The terminal report shows the covered and missed lines for each module.
The generated `coverage.xml` is suitable for other coverage-reporting tools.

## Continuous integration

The dedicated coverage job runs on Python 3.13 for pushes and pull requests.
It executes the same unittest discovery command as the compatibility matrix,
prints a per-file report, and uploads `coverage.xml` as a workflow artifact.
The artifact is retained for 14 days.

Coverage is reported but is not yet a merge threshold. Establishing a
meaningful minimum requires a baseline and deliberate coverage of the
existing edge cases; an arbitrary threshold would hide rather than improve
test quality. The report makes gaps visible so future changes can raise
coverage intentionally.
