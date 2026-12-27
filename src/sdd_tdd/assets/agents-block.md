## Workflow: spec first, test first

New features and changes to what the user sees go through Spec Kit, with TDD inside it (`docs/sdd-tdd.md`):
`/speckit-specify` → `/speckit-plan` → `/speckit-tasks` → `/speckit-analyze` → `/speckit-implement` →
`/speckit-converge`. Wait for the user's review after the spec, the plan and the tasks.
`.specify/memory/constitution.md` holds the principles.

```sh
scripts/tdd suites                        # the test suites of this project (.specify/tdd.json)
scripts/tdd red   T004 [@suite] <test>    # the new test must fail (recorded in specs/<feature>/tdd.md)
scripts/tdd green T004 [@suite] <test>    # the same test must pass
scripts/tdd gate                          # red and green for every test task, linters, every suite
scripts/tdd gate --no-feature             # the same without a feature: bug fixes, refactoring, CI
scripts/tdd mutate [--since main] [@suite]  # breaks the changed lines one by one: does a test notice?
```

A feature needs unit, integration and e2e tests, unless `plan.md` gives a reason (`scripts/tdd check` enforces this).

A bug fix needs no spec: write a test that reproduces the bug, record it with `scripts/tdd red BUG-12 [@suite] <test>`, fix the
bug, then record `green` with the same id and arguments. The id is the ticket's, or a short name such as `BUG-empty-cart`. Docs,
packaging and pure styling are done directly.

The `speckit-*` skills, `scripts/tdd` and `.specify/` (except `memory/`, `project/` and `tdd.json`) are installed by `sdd-tdd`. Do
not edit them by hand: rules of this project for a step or template go into `.specify/project/`, then run `sdd-tdd init` again.
