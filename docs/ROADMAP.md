# DevForge Roadmap

This roadmap is a guide, not a promise that every item will be implemented in one pass. Each feature should include tests, examples, and documentation.

## Phase 1 — Foundations
- [x] Python package structure and command-line entry point
- [x] Binary search and linear search
- [x] Stable merge sort
- [x] Unit tests for core algorithms
- [x] Input parsing and reusable validation helpers

## Phase 2 — Data structures
- [x] Stack and queue abstractions
- [x] Singly and doubly linked lists
- [x] Hash map with collision handling
- [x] Binary search tree and traversal algorithms
- [x] Heap and priority queue

## Phase 3 — Developer utilities
- [x] Structured logging helpers
- [x] Configuration loading and validation
- [x] File inventory and duplicate detection
- [x] Safe batch file operations with dry-run mode
- [x] JSON and CSV inspection tools

## Phase 4 — Quality and delivery
- [x] Continuous integration on pull requests
- [ ] Static checks and formatting
- [x] Coverage reporting
- [x] Versioned releases and change log
- [x] Usage examples and performance notes

The static-check milestone is in progress: Ruff linting is enforced, and
format checking covers files outside the explicitly documented legacy
formatter exclusions. Complete the formatting cleanup before checking this
item off.

Coverage is collected by a dedicated Python 3.13 CI job and published as a
14-day workflow artifact. It is currently informational; establish a
defensible coverage baseline before introducing a minimum threshold.

The release workflow runs for version tags (v*), verifies that the tag matches
the package version in pyproject.toml, builds a source distribution and wheel,
and publishes both as GitHub Release assets. CHANGELOG.md tracks unreleased
and published changes; see docs/RELEASING.md for the release checklist.

Practical end-to-end examples and a performance reference for the main
algorithms and file/data utilities are available in docs/WORKFLOWS.md. The
guide includes safety notes for file operations and distinguishes streaming
CSV inspection from in-memory JSON parsing.

## Definition of done

A feature is complete when its behavior is documented, its edge cases are tested, and its public interface is understandable without reading its implementation.
