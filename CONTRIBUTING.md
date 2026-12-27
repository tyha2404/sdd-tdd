# Contributing

```sh
uv run pytest -n auto                    # skips frameworks that are not on your machine
SDD_TDD_NPM=1 uv run pytest -n auto      # adds Vitest, Jest and Playwright, installed from npm
uv run ruff check
uv run sdd-tdd init /path/to/a/project   # try your version
```

| Path | |
|---|---|
| `src/sdd_tdd/assets/` | Everything that is copied into a project: `tdd`, preset, workflow, templates, guides |
| `src/sdd_tdd/detect.py` | Finds test suites and linters |
| `src/sdd_tdd/cli.py` | `sdd-tdd init` |

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

- A change starts with a failing test. Runners are tested against the real framework, not recorded output.
- `assets/tdd` is copied into projects: keep it one file, standard library only, for Python 3.9+.
- Change `guide.en.md` and `guide.vi.md` together. If you do not write Vietnamese, say so in the pull request.

## A new test framework

Add a `run_…` function to `assets/tdd` and `RUNNERS`, detection to `detect.py`, a test with `walk()` in `tests/test_runners.py`, and a row
in both guides. The runner must tell four things apart: passed, failed, no test matched, and could not run at all.

## Upgrading Spec Kit

The version is pinned in `pyproject.toml`, because the preset wraps its commands. Change it, run `uv lock` and all tests, and read the
diff of a project after `init`.

## Releasing

Set the version in `pyproject.toml`, describe it in `CHANGELOG.md` and push `main`. When CI is green there, push a tag such as
`v1.0.0`. The release workflow tests on Linux only, since CI covers macOS, then builds and creates a GitHub release. The package is not on PyPI. `uv tool install` takes `main`, so keep it releasable.
