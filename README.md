# sdd-tdd

[![CI](https://github.com/tyha2404/sdd-tdd/actions/workflows/ci.yml/badge.svg)](https://github.com/tyha2404/sdd-tdd/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/tyha2404/sdd-tdd)](https://github.com/tyha2404/sdd-tdd/releases)

[Tiếng Việt](https://github.com/tyha2404/sdd-tdd/blob/main/README.vi.md)

One command that makes your coding agent write the spec first and the test first, in any project.

It installs [Spec Kit](https://github.com/github/spec-kit) for the specification, and adds what Spec Kit leaves optional: every
behavior starts with a test that was **seen to fail**. A small script runs the tests, refuses shortcuts and keeps the log.

```console
$ scripts/tdd green T001 . -run 'TestAdd$'
tdd: T001 has no red run of `@go . -run 'TestAdd$'`: see the test fail first

$ scripts/tdd red T001 . -run 'TestAdd$'
--- FAIL: TestAdd (0.00s)
tdd: T001 is red. Check that it fails for the expected reason, then write the least code that passes.
```

## Install

You need [uv](https://docs.astral.sh/uv/) and macOS or Linux (on Windows, use WSL). Spec Kit comes with it.

```sh
uv tool install git+https://github.com/tyha2404/sdd-tdd
cd your-project
sdd-tdd init
```

If `sdd-tdd` is not found, run `uv tool update-shell` and open a new terminal. For a fixed version, add its tag: `…/sdd-tdd@v1.0.1`.

Check `.specify/tdd.json`, commit, then open Claude Code and type `/speckit-specify <feature>`. The full guide is in
`docs/sdd-tdd.md` of your project ([read it here](https://github.com/tyha2404/sdd-tdd/blob/main/src/sdd_tdd/assets/guide.en.md)).

Your teammates and CI do not need this package: everything is in your repository, and `scripts/tdd` only needs Python 3.9+.

## How it works

```mermaid
flowchart TD
    feature(["New feature"]) --> specify["Spec<br/>you review"] --> plan["Plan<br/>you review"] --> tasks["Tasks<br/>you review"]
    tasks --> e2eRed["E2E test<br/>RED"] --> red["Unit or integration test<br/>RED"] --> green["Least code<br/>GREEN"] --> refactor["Refactor"]
    refactor -- "next behavior" --> red
    refactor -- "story complete" --> e2eGreen["E2E test<br/>GREEN"]
    e2eGreen -- "next story" --> e2eRed
    e2eGreen --> converge["Compare code and tests<br/>with the spec"]
    converge -- "something is missing" --> e2eRed
    converge --> gate["scripts/tdd gate"] --> done(["Done"])
    bug(["Bug"]) --> bugRed["Test that reproduces it<br/>RED"] --> bugGreen["Fix<br/>GREEN"] -- "--no-feature" --> gate

    classDef human fill:#fde68a,stroke:#b45309,color:#111
    classDef bad fill:#fecaca,stroke:#b91c1c,color:#111
    classDef good fill:#bbf7d0,stroke:#15803d,color:#111
    class specify,plan,tasks human
    class e2eRed,red,bugRed bad
    class e2eGreen,green,bugGreen,done good
```

Yellow is where you review, red is a test that must fail, green is a test that must pass. The
[guide](https://github.com/tyha2404/sdd-tdd/blob/main/src/sdd_tdd/assets/guide.en.md) has the full diagram.

1. **Spec, plan, tasks**: your agent writes them, and you review each one. The plan has a table that gives every acceptance scenario
   a test, at unit, integration or e2e level. Scenarios and edge cases have ids, and the gate fails while one has no test.
2. **Red, green, refactor**: `scripts/tdd red` accepts only a test that runs and fails. A build error, a skipped test, a name that
   matches nothing or a test that already passes is refused. `scripts/tdd green` accepts only the same test, passing.
3. **Gate**: `scripts/tdd gate` checks the log, then runs your linters and every test suite. In CI: `scripts/tdd gate --no-feature`.

To see whether the tests check enough, `scripts/tdd mutate` breaks the lines you changed, one small change at a time, and reports each
one that no test notices.

A bug fix needs no spec, only its red and green run: `scripts/tdd red BUG-12 <test>`. With `sdd-tdd init --hooks`, Claude Code is
also reminded when it edits code while no test is red.

It guards against skipped steps, not against bad faith: it cannot tell whether a test fails for the right reason, so read the failures.

## What it supports

- **Test frameworks**, detected for you: Vitest, Jest, Playwright, `node --test`, Go, cargo and pytest, also several in one repository.
  Others work through a JUnit XML report or their exit status; see the guide.
- **Coding agents**: Claude Code by default. Others that Spec Kit supports: `sdd-tdd init --integration codex`
  (list: `sdd-tdd specify integration list`). Claude Code and Codex are covered by tests.
- **Guide language**: English, or Vietnamese with `--lang vi`.

## What it changes in your project

| Path | |
|---|---|
| `.specify/`, the agent's `speckit-*` skills | Spec Kit with a test-first preset and a workflow with review gates |
| `.specify/tdd.json` | Your test suites and linters; yours to edit |
| `.specify/project/` | Optional, written by you: your own rules for the steps and templates |
| `scripts/tdd`, `docs/sdd-tdd.md` | The script and the guide |
| `CLAUDE.md` / `AGENTS.md` | One marked section is added |
| `.claude/settings.json` | Only with `--hooks`: one hook is added |

**Update**: `uv tool upgrade sdd-tdd`, then `sdd-tdd init` in the project. Your constitution, `tdd.json` and files of ours that you edited are kept. If Spec Kit files have
uncommitted changes, the command stops; `--force` overwrites them.

**Remove**: run `sdd-tdd init --no-hooks` if you added the hook, then delete the paths above (not your whole `CLAUDE.md`,
`AGENTS.md` or `settings.json`) and the section between the `sdd-tdd` markers. Your `specs/` folder is plain Markdown.

`scripts/tdd` runs the commands in `.specify/tdd.json`. As with npm scripts, review that file before running it in a repository you do
not trust.

## Contributing

See [CONTRIBUTING.md](https://github.com/tyha2404/sdd-tdd/blob/main/CONTRIBUTING.md).

Licensed under [Apache-2.0](https://github.com/tyha2404/sdd-tdd/blob/main/LICENSE). An independent project, not affiliated with GitHub;
parts are adapted from Spec Kit (MIT, see [NOTICE](https://github.com/tyha2404/sdd-tdd/blob/main/NOTICE)).
