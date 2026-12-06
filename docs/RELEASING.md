# Releasing DevForge

DevForge uses Semantic Versioning and publishes Python source and wheel
distributions as GitHub Release assets.

## Prepare a release

1. Choose the next version:
   - Patch (0.1.1) for compatible bug fixes.
   - Minor (0.2.0) for backward-compatible functionality.
   - Major (1.0.0) for incompatible public API changes.
2. Update the project version in pyproject.toml.
3. Move the relevant entries from the Unreleased section in CHANGELOG.md into
   a new version heading and summarize user-visible changes.
4. Run the local quality checks and complete test suite:

       python -m pip install -e ".[dev]"
       ruff check .
       ruff format --check .
       python -m unittest discover -s tests -v
       coverage run -m unittest discover -s tests -v
       coverage report --show-missing

5. Commit the version and changelog updates to main.
6. Create and push an annotated tag that exactly matches the package version:

       git tag -a v0.1.0 -m "DevForge 0.1.0"
       git push origin v0.1.0

   Replace 0.1.0 with the version selected in step 1.

## Automated release

Pushing a v* tag starts the release workflow in
../.github/workflows/release.yml. It:

- Checks that the tag matches the package version in pyproject.toml.
- Builds a source distribution (.tar.gz) and a wheel (.whl).
- Creates a GitHub Release with generated release notes.
- Attaches both distribution files to that release.

A mismatched tag fails before building or publishing. The workflow requires
the repository's standard GITHUB_TOKEN with contents: write; no personal
access token or package registry credentials are needed.

## Changelog rules

- Keep unreleased work under Unreleased.
- Group entries under Added, Changed, Fixed, Removed, or Security.
- Describe user-visible behavior rather than internal commit details.
- Move entries into a dated version section when preparing a release.
- Do not mark a version as released until its GitHub Release exists.
