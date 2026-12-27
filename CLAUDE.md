# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

`sdd-tdd` is a Python package, installed from GitHub with `uv tool install` (it is not on PyPI), whose one command, `sdd-tdd init`, installs Spec Kit plus a test-first layer into someone else's project.

## Commands

```sh
uv run pytest -n auto                                    # skips frameworks that are not on this machine
SDD_TDD_NPM=1 uv run pytest -n auto                      # adds Vitest, Jest and Playwright, installed from npm (CI does this)
uv run pytest tests/test_init.py::test_init_then_update  # one test
uv run ruff check                                        # also lints assets/tdd, which has no .py extension
uv run sdd-tdd init /path/to/a/project                   # try the working copy on a project
uv run --no-project --python 3.9 python src/sdd_tdd/assets/tdd --help   # CI check: the copied script still runs on 3.9
```

## Architecture

There are two programs, with different constraints:

- **The installer** (`cli.py`, `detect.py`): Python 3.11+, runs from the package.
- **The installed script** (`assets/tdd`, becomes `scripts/tdd` in the target project): runs without this package. Keep it one file, standard library only, Python 3.9+. It cannot import from `sdd_tdd`.

They meet in `.specify/tdd.json`: `detect.py` writes its `suites` and `gate`, `assets/tdd` reads them. A suite's `runner` must be a key of `RUNNERS` in `assets/tdd`.

### `init`

`cli.py` runs the bundled `specify` CLI as a subprocess, adds our preset and workflow through it, then writes our own files. `init` is also the update command, so it must be safe to run again:

- `Installer.write` keeps a file the project edited, by comparing it with the hashes in `.specify/sdd-tdd.json`. The constitution and a `tdd.json` that has suites are never replaced, not even with `--force`.
- It stops when files Spec Kit would overwrite have uncommitted changes, unless `--force` is given.
- `CLAUDE.md` / `AGENTS.md` in the target only get the block between the `sdd-tdd` markers (`assets/agents-block.md`).
- `.specify/project/` is the project's own: `add_preset` puts its `commands/*.md` before `{CORE_TEMPLATE}`, and `init` appends its `templates/*.md` to the overrides. Names outside `PROJECT_FILES` are refused.
- No path of the installing machine may end up in the project (a test greps for this).

Templates are installed as finished files in `.specify/templates/overrides/`, not as preset templates, because Spec Kit's scripts need PyYAML to read a preset. In `assets/templates/`, `X-template.md` replaces the core template and `X-addendum.md` is appended to it. The files in `assets/preset/commands/` wrap Spec Kit's commands at `{CORE_TEMPLATE}`, which is why `specify-cli` is pinned to an exact version.

### `scripts/tdd`

`red` and `green` run one test through a `run_…` function that fills a `Result`, then append a row to `specs/<feature>/tdd.md`. Ids such as `BUG-12` go to `specs/bugs/<id>.md` instead and need no active feature. `green` needs an earlier RED row with the identical command. `check` compares that log with `tasks.md` and `plan.md`; `gate` runs `check`, the bug logs, the linters and every suite; `--no-feature` leaves out `check`, which CI needs because Spec Kit gitignores `.specify/feature.json`. `mutate` edits the project's code in place: `try_mutant` writes `.specify/mutant.json` and `.specify/mutant-original` first, and `restore` puts the file back, also from the next run after a crash; keep that order. `hook` is the Claude Code PreToolUse reminder that `init --hooks` registers in `.claude/settings.json`; it must never block or fail. Refusals raise `Stop` with a message that says what to do about it.

`check` parses Markdown with regular expressions, so these texts are a format shared by the script, `assets/preset/commands/`, `assets/templates/` and the guides; change them together:

- `- [ ] T004 [US1] Test (unit|integration|e2e): …` in `tasks.md`
- `No e2e tests: <reason>` and `No e2e tests (US1): <reason>` (the first form also for unit and integration) in `plan.md`
- `1. **US1/AC1** **Given** …` and `- **EC1** …` in `spec.md` (`number_scenarios` in `cli.py` puts the ids into Spec Kit's template), and `No test (EC1): <reason>` in `plan.md`
- the row format of `tdd.md` (`record` writes it, `read_log` reads it)

## Rules of this repository

- A change starts with a failing test. Runners are tested against the real framework, not recorded output.
- Change `guide.en.md` and `guide.vi.md` together; a test compares their headings, code blocks and table rows.
- **New test framework**: a `run_…` function and `RUNNERS` entry in `assets/tdd`, detection in `detect.py`, a test with `walk()` in `tests/test_runners.py`, a row in both guides. The runner must tell four things apart: passed, failed, no test matched, could not run at all.
- **Upgrading Spec Kit**: change the pin in `pyproject.toml`, run `uv lock` and all tests, and read the diff of a project after `init`.
- **Releasing**: set the version in `pyproject.toml`, describe it in `CHANGELOG.md`, push `main`, and when CI is green there push a matching tag (`v1.0.0`). `release.yml` tests on Linux only, checks that the tag matches, and creates a GitHub release with the built files. Users install from `main`, so keep it releasable.
