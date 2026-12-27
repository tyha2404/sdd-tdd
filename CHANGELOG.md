# Changelog

## 1.2.1 - 2026-12-28

- `scripts/tdd mutate` only breaks code in a language that the suite's framework can test. With cargo and Vitest in one project,
  `mutate @rust` also broke the TypeScript and reported every such change as unnoticed. Playwright, `junit` and `exit` still cover
  every language.
- Stopping `scripts/tdd mutate` at a bad moment could leave a source file empty or changed, or its tests running. It now puts the code
  back and stops the tests whenever it is interrupted.

## 1.2.0 - 2026-12-27

Not released on its own: 1.2.1 has these changes.

- `scripts/tdd mutate` breaks the changed lines on purpose, one small change at a time, and reports the ones that no test notices. It
  works with every suite, needs git and is not part of `gate`. The implement and converge steps use it.
- The diagram in the guides shows bug fixes with `scripts/tdd`, the ids of scenarios and edge cases, and edge cases found late. The
  READMEs have a short one.
- The installed tasks, implement and converge steps name `scripts/tdd` again. Spec Kit had turned it into `.specify/scripts/tdd`, which
  does not exist. Run `sdd-tdd init` again to correct a project. The same goes for paths such as
  `scripts/start-db.sh` in a project's own rules in `.specify/project/commands/`: they stay as written.

## 1.1.0 - 2026-12-27

- `.specify/project/` holds a project's own rules for the steps and templates. `init` adds them to the installed ones, so they survive
  updates.
- An edge case found late, while coding, in `converge` or by hand, goes into `spec.md` with an id, not only into a test.
- State of workflow runs stays out of git, and `init` keeps the lines you added to `.specify/.gitignore`.
- The implement step knows that cargo needs `--no-fail-fast` when a test is in several test files.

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
