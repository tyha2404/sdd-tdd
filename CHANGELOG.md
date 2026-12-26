# Changelog

## 1.0.2 - 2026-12-26

- Acceptance scenarios (`US1/AC1`) and edge cases (`EC1`) have ids in `spec.md`, and `scripts/tdd check` fails while one has no test.
  Specs without ids are not affected.
- `init` checks `.claude/settings.json` and `.specify/tdd.json` before it installs anything, and explains what is wrong with them.

## 1.0.1 - 2026-12-26

Released on GitHub instead of PyPI: install with `uv tool install git+https://github.com/tyha2404/sdd-tdd`. The guides say so too.

## 1.0.0 - 2026-12-26

First release: `sdd-tdd init`, `scripts/tdd` for Vitest, Jest, Playwright, `node --test`, Go, cargo, pytest and JUnit reports, on top of
Spec Kit 1.5.1. Bug fixes are logged without a spec (`scripts/tdd red BUG-12`), `gate --no-feature` runs in CI, and `init --hooks` adds a
reminder for Claude Code. Guide in English and Vietnamese.
