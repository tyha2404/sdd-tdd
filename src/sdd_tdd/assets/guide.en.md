# Development workflow: SDD + TDD

This project uses [GitHub Spec Kit](https://github.com/github/spec-kit) for SDD (write the specification first) and `scripts/tdd` for
TDD (write the test first). SDD decides **what** to build; each acceptance scenario becomes a test, and TDD decides **how** the code
is written.

## Diagram

```mermaid
flowchart TD
    start(["Something to do"]) --> kind{"What kind?"}
    kind -- "new feature,<br/>changed behavior" --> specify
    kind -- "bug fix" --> bugRed
    kind -- "refactor" --> charac
    kind -- "docs, packaging,<br/>pure styling" --> direct["Do it directly"]

    subgraph SDD ["PART 1 · SDD: what to build"]
        constitution[["constitution.md<br/>principles for every step"]] -.-> specify
        specify["1 · /speckit-specify<br/>→ spec.md<br/>user stories, scenarios US1/AC1, edge cases EC1"] --> clear{"Anything unclear?"}
        clear -- "yes" --> clarify["2 · /speckit-clarify<br/>→ updates spec.md"]
        clarify --> g1
        clear -- "no" --> g1{"YOU REVIEW<br/>the spec"}
        g1 -- "change" --> specify
        g1 -- "ok" --> plan["3 · /speckit-plan<br/>→ plan.md<br/>Test Strategy: levels, suites"]
        plan --> g2{"YOU REVIEW<br/>the plan"}
        g2 -- "change" --> plan
        g2 -- "ok" --> tasks["4 · /speckit-tasks<br/>→ tasks.md<br/>tests come before code, and name their AC or EC"]
        tasks --> analyze["5 · /speckit-analyze<br/>finds contradictions"]
        analyze --> g3{"YOU REVIEW<br/>the tasks"}
        g3 -- "change" --> tasks
    end

    g3 -- "ok" --> e2eRed

    subgraph TDD ["PART 2 · TDD: how to build it (6 · /speckit-implement, logged in tdd.md)"]
        e2eRed["Write the E2E test of the story<br/>tdd red → RED, leave it red"] --> level{"Level of the<br/>next behavior?"}
        level -- "logic" --> unit["Write a UNIT test"]
        level -- "database, API,<br/>parts together" --> integ["Write an INTEGRATION test<br/>with the real service"]
        unit --> red["RED · tdd red<br/>must fail for the right reason"]
        integ --> red
        red --> green["GREEN · tdd green<br/>least code that passes"]
        green --> refactor["REFACTOR<br/>clean up, tests stay green"]
        refactor --> more{"More behavior<br/>in the story?"}
        more -- "yes" --> level
        more -- "no" --> view["Connect it to the UI,<br/>route or command"]
        view --> e2eGreen["E2E test of the story<br/>tdd green → GREEN"]
        e2eGreen --> stories{"More stories?"}
        stories -- "yes" --> e2eRed
    end

    stories -- "no" --> converge

    subgraph VERIFY ["PART 3 · Verify: does the code match the spec"]
        converge["7 · /speckit-converge<br/>compares code and tests with the spec"] --> gap{"Anything missing?"}
        gap -- "no" --> gate["8 · tdd gate<br/>red, green and 3 levels<br/>a test for every AC and EC<br/>linters<br/>every test suite"]
        gate --> pass{"Passes?"}
    end

    gap -- "a test or code:<br/>add tasks" --> e2eRed
    gap -- "an edge case that<br/>the spec does not list" --> late{"YOU REVIEW<br/>add it to spec.md<br/>with the next EC id"}
    late -- "ok: add tasks" --> e2eRed
    pass -- "no: fix" --> gate
    pass -- "ok" --> done(["DONE<br/>docs updated<br/>report says what was checked by hand"])

    subgraph SHORT ["SHORT PATH · no spec needed"]
        bugRed["Write a test that reproduces it<br/>tdd red BUG-12 → RED"] --> bugGreen["Fix it<br/>tdd green BUG-12 → GREEN"]
        charac["Missing tests? Write<br/>Characterize tests → GREEN"] --> reshape["Restructure<br/>tests stay GREEN"]
        bugGreen --> ci["tdd gate --no-feature<br/>linters and all tests"]
        reshape --> ci
    end

    ci --> done
    direct --> done

    classDef human fill:#fde68a,stroke:#b45309,color:#111
    classDef bad fill:#fecaca,stroke:#b91c1c,color:#111
    classDef good fill:#bbf7d0,stroke:#15803d,color:#111
    class g1,g2,g3,late human
    class e2eRed,red,bugRed bad
    class e2eGreen,green,bugGreen,done good
```

Yellow is where you review, red is a test that must fail, green is a test that must pass.

## Steps

| Step | Command in Claude Code | Result | What you look at |
|---|---|---|---|
| 1 | `/speckit-specify <feature description>` | `specs/NNN-name/spec.md` | Can a test prove every scenario? |
| 2 | `/speckit-clarify` (if anything is unclear) | updates `spec.md` | |
| 3 | `/speckit-plan` | `plan.md` | Test Strategy table: every scenario, at the right level |
| 4 | `/speckit-tasks` | `tasks.md` | Each story starts with its e2e test, then pairs of test and code |
| 5 | `/speckit-analyze` | a report | Contradictions between spec, plan and tasks |
| 6 | `/speckit-implement` | code and `tdd.md` | |
| 7 | `/speckit-converge` | appends missing tasks | Repeat 6 and 7 until it says `Converged` |
| 8 | `scripts/tdd gate` | pass or fail | |

Coding agents other than Claude Code may have their own syntax for these commands.

### When to use it

| Work | Process |
|---|---|
| A new feature, or a change to what the user sees | All the steps above |
| Bug fix | No spec. Write a test that reproduces the bug, see it red, then fix it: see "Bug fixes" below |
| Refactoring | Existing tests pass before and after. If tests are missing, write `Characterize:` tests first |
| Docs, packaging, pure styling | Do it directly |

## Three levels of tests

| Level | What it checks |
|---|---|
| **Unit** | One piece of logic, without a database, network or browser |
| **Integration** | Parts working together and with the real services they need, not mocks of them |
| **E2E** | The user's path through the real entrance: a browser, HTTP to a running API, a command line |

A feature needs all three, and every user story has at least one e2e test. To leave a level out, write the reason on a line of its
own in `plan.md`, for you to review: `No integration tests: <reason>`, or for one story: `No e2e tests (US2): <reason>`.

### Scenarios and edge cases

In `spec.md` every acceptance scenario has an id (`US1/AC1`), and so has every edge case (`EC1`). `scripts/tdd check` fails while one
of them is in no `Test (…):` or `Characterize:` task. The ways out are for you to review in `plan.md`: `manual` as its level in the
Test Strategy, or a line `No test (EC1): <reason>`. A spec without any ids, written before version 1.0.2, is not checked for this.

The script cannot know which edge cases the spec forgot. When you review the spec, think of: empty, one, very many; the longest and
the strangest input; the same action twice or by two people at once; no permission; no network or a service that fails halfway.
A case found later, in `converge` or by hand, goes into the spec too, with the next free id.

## The TDD cycle

```sh
scripts/tdd suites                          # the test suites of this project
scripts/tdd red   T004 [@suite] <test>      # the new test must fail
scripts/tdd green T004 [@suite] <test>      # the same test must pass
scripts/tdd check                           # red, green, the three levels and every scenario
scripts/tdd gate                            # check + linters + every suite
scripts/tdd gate --no-feature               # linters + every suite, for CI and work without a spec
scripts/tdd mutate                          # break the changed lines: does a test notice?
```

`T004` is the id of the `Test (…):` task in `tasks.md`. `<test>` is the arguments of the test framework. With more than one suite,
`@suite` is required:

| Framework | Example |
|---|---|
| Vitest, Jest | `scripts/tdd red T004 @unit src/cart.test.ts -t "adds an item"` |
| Playwright | `scripts/tdd red T004 @e2e tests/cart.spec.ts -g "adds an item"` |
| Go | `scripts/tdd red T004 ./internal/cart -run 'TestAddItem$'` |
| pytest | `scripts/tdd red T004 tests/test_cart.py::test_adds_item` |
| cargo | `scripts/tdd red T004 -p cart adds_item` |

The script refuses when:

- the code does not compile or the test file does not load: add stubs that fail with "not implemented", so that the test fails for
  the right reason;
- the new test passes at once, or no test matches the name;
- `green` is run without an earlier `red` of the same command;
- the test was skipped.

The script cannot tell whether a test fails for the right reason. Whoever writes it still has to read the failure.

### Bug fixes

```sh
scripts/tdd red   BUG-12 [@suite] <test>    # the test that reproduces the bug fails
scripts/tdd green BUG-12 [@suite] <test>    # the same test passes after the fix
```

Use the id of your ticket (`PAY-42`) or a short name (`BUG-empty-cart`). No active feature is needed. The runs are noted in
`specs/bugs/<id>.md`, and `gate` fails while a bug has a red run without a green one. Delete the file if you drop the fix.

### Would a test notice?

A test can go from red to green and still check too little. `mutate` makes small changes to the lines you changed, one at a time, and
runs the suite for each: `<` becomes `<=`, `&&` becomes `||`, an `if` is reversed, a call is left out. A change that no test notices
is reported:

```sh
scripts/tdd mutate @unit                    # lines that are not committed yet
scripts/tdd mutate --since main @unit       # every line since the branch began
scripts/tdd mutate --max 100 @unit src/cart # more than 30 changes, with only these tests
```

- For each reported line, add the check that would have failed. The new test passes at once, so its task is a `Characterize:` task.
- Some changes make no difference to anybody, such as `<` for `<=` where both give the same result. Leave those.
- Name the suite that is meant to cover the code. Code that only another suite tests is reported as unnoticed. Code in a language
  that the framework cannot test is left out: cargo does not break TypeScript.
- The suite runs once per change, so use a fast one. A suite that writes to a database does so with broken code: use a test database.
- The code is changed in place and put back after each run. Do not edit it meanwhile. After a crash, the next `scripts/tdd` run
  puts it back.
- It is not part of `gate`, since a person has to judge the result. It needs git, and works best on formatted code. With the runner
  `exit`, a change that does not compile counts as noticed.

## CI

In CI, use `gate --no-feature`: Spec Kit keeps the active feature in `.specify/feature.json`, which is not in git. For GitHub
Actions, add the steps that install your own project to this:

```yaml
name: Gate
on: [pull_request]
permissions:
  contents: read
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      # install your languages and dependencies here
      - run: scripts/tdd gate --no-feature
```

To check the test log of one feature too, name its folder: `SPECIFY_FEATURE_DIRECTORY=specs/001-cart scripts/tdd gate`.

## Reminder for Claude Code

The agent is told to work test-first, but nothing stops it from writing code first. `sdd-tdd init --hooks` adds a hook to
`.claude/settings.json` that reminds it when it edits code while no test is red, once per cycle. It never blocks an edit, because
stubs and refactoring are fine without a red test. `--no-hooks` takes it out again.

## Configuration: `.specify/tdd.json`

`sdd-tdd init` detects the suites and creates this file. After that it belongs to the project: edit it and commit it.

```json
{
  "suites": {
    "unit": { "runner": "vitest", "command": "vitest run", "dir": "web" },
    "api": { "runner": "go", "command": "go test", "dir": "api", "all": ["./..."] },
    "e2e": { "runner": "playwright", "command": "playwright test", "dir": "web", "gate": false }
  },
  "gate": ["make lint", { "dir": "web", "run": "npm run lint" }],
  "setup": "docker compose up -d --wait; export DATABASE_URL=postgres://localhost/test",
  "skip_patterns": ["skipping: .* is not set"]
}
```

| Key | Meaning |
|---|---|
| `suites.*.runner` | `vitest`, `jest`, `playwright`, `node`, `go`, `cargo`, `pytest`, `junit` or `exit` |
| `suites.*.command` | The test command, without a test name. Tools in `node_modules/.bin` and `.venv/bin` are found |
| `suites.*.dir` | Folder to run in, the project root by default |
| `suites.*.all` | Arguments that run the whole suite in `gate` |
| `suites.*.gate` | `false` leaves this suite out of `gate` |
| `gate` | Commands that must pass before the tests run: linters, type checks |
| `setup` | Bash that runs once at the start of `gate`; what it exports is there for the steps after it. `red` and `green` do not run it |
| `mutate_timeout` | Seconds after which `mutate` stops a run and counts the change as noticed. By default 5 times a normal run, at least 60 |
| `skip_patterns` | Regexes to look for in test output, for tests that skip themselves and still report a pass |

Other frameworks: use `junit` if it can write a JUnit XML file, with `{report}` where the file path goes, such as
`"vendor/bin/phpunit --log-junit {report}"`. If not, use `exit`, which only looks at the exit status. The script then cannot tell a
failing test from a build error or a misspelled test name.

## Your own rules: `.specify/project/`

Do not edit the installed templates and `speckit-*` skills: an update would no longer reach them. Put what is special about your
project into these files, all optional, then run `sdd-tdd init` again and commit:

| File in `.specify/project/` | Added to |
|---|---|
| `commands/tasks.md`, `commands/implement.md`, `commands/converge.md` | The rules of that step, after the ones of `sdd-tdd` |
| `templates/spec.md`, `templates/plan.md`, `templates/tasks.md` | The end of that template, such as a section every spec must fill in |

Examples: how to start the test databases, where each level of test lives, what every write must respect. Rules for every kind of
work belong in `CLAUDE.md` / `AGENTS.md`, and principles in the constitution.

## Running the whole chain from a terminal

This needs `sdd-tdd` on your machine: `uv tool install git+https://github.com/tyha2404/sdd-tdd`.

```sh
sdd-tdd specify workflow run sdd-tdd -i spec="Feature description"
sdd-tdd specify workflow resume <run_id>     # go on after a review gate or a failure
```

It calls `claude -p` for each step and stops at three review gates. `claude -p` cannot ask for permission, so allow the commands your
project needs beforehand, for example:

```sh
export SPECKIT_INTEGRATION_CLAUDE_EXTRA_ARGS='--permission-mode acceptEdits --allowedTools "Bash(scripts/tdd *)" "Bash(.specify/scripts/*)"'
```

## Files

| File | Whose it is |
|---|---|
| `.specify/memory/constitution.md` | The project's: principles for every feature. Change it with `/speckit-constitution` |
| `.specify/tdd.json` | The project's: test suites and gate |
| `.specify/project/` | The project's: its own rules for the steps and templates |
| `specs/NNN-name/` | The project's: spec, plan, tasks and TDD log of one feature |
| `specs/bugs/` | The project's: red and green runs of bug fixes |
| `scripts/tdd`, `docs/sdd-tdd.md`, the rest of `.specify/`, the `speckit-*` skills | Installed by `sdd-tdd`. Do not edit by hand |

To update, run `uv tool upgrade sdd-tdd`, then `sdd-tdd init` in the project.
