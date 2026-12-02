# DevForge

**A practical, evolving developer toolkit built from fundamentals to production-minded engineering.**

[![CI](https://github.com/Kasib007-max/DevForge/actions/workflows/ci.yml/badge.svg)](https://github.com/Kasib007-max/DevForge/actions/workflows/ci.yml)

DevForge is a hands-on software engineering workspace focused on implementing useful tools, core computer science concepts, and reliable development practices. The goal is to build real, tested features—not collect disconnected snippets.

## Project tracks

| Track | Focus |
|---|---|
| Algorithms | Sorting, searching, complexity analysis, and reusable implementations |
| Data structures | Stacks, queues, linked lists, hash maps, trees, heaps, and priority queues |
| Python utilities | Automation scripts, file processing, and validation |
| Developer tooling | Structured logging, configuration, file inspection, and safe operations |
| Engineering practice | Documentation, test coverage, and maintainable code |

## Current progress

**Phase 1 — Foundations: complete**

**Phase 2 — Data structures: complete**

**Phase 3 — Developer utilities: complete**

- [x] Structured logging helpers
- [x] Configuration loading and validation
- [x] File inventory and duplicate detection
- [x] Safe batch file operations with dry-run mode
- [x] JSON and CSV inspection tools

**Phase 4 — Quality and delivery: in progress**

- [x] Continuous integration on pull requests
- [ ] Static checks and formatting
- [ ] Coverage reporting
- [ ] Versioned releases and change log
- [ ] Usage examples and performance notes

See [the roadmap](docs/ROADMAP.md) for the complete development plan and
[the CI guide](docs/CI.md) for workflow behavior and local commands.

## Quick start

Run the test suite from the repository root:

    python -m unittest discover -s tests -v

Show the command-line help after installing the project:

    devforge --help

Inspect a JSON document or CSV file:

    devforge inspect-json sample.json
    devforge inspect-csv sample.csv

The same tools are available from Python:

    from devforge import inspect_csv, inspect_json

    json_report = inspect_json("sample.json")
    csv_report = inspect_csv("sample.csv")

See the guides in docs/ for logging, configuration, file inventory, safe file
operations, JSON/CSV inspection, and continuous integration examples.

No third-party runtime dependencies are required.

## Repository layout

    DevForge/
    ├── .github/workflows/ # Automated checks for pushes and pull requests
    ├── devforge/          # Algorithms, data structures, validation, utilities, and CLI
    ├── tests/             # Automated unit tests
    ├── docs/              # Design notes, roadmap, and usage guides
    └── README.md

## Development principles

1. Prefer readable implementations over clever tricks.
2. Validate inputs and handle edge cases.
3. Add tests alongside new behavior.
4. Explain algorithmic complexity where relevant.
5. Keep each change focused and documented.

## Status

Features are added incrementally. Each completed feature includes tests and documentation before its roadmap item is marked complete.

---

Built as a long-term software engineering practice project.
