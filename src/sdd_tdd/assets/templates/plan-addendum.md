## Test Strategy *(mandatory)*

<!--
  At least one row per acceptance scenario and edge case of spec.md. A scenario
  can need several levels: the rule in a unit test, its query in an integration
  test, the way to it in an e2e test.

  - unit: one piece of logic, no database, network or browser.
  - integration: parts working together with the real service they need
    (database, queue, file system), not a mock of it.
  - e2e: the user's path through the product's real entrance: a browser or app
    window, HTTP requests to a running API, a command line, a library's public
    API. It checks what the user sees and what was stored.
    Every user story has at least one.
  - manual: only what no test can show (looks, native dialogs, other companies'
    services).

  "Suite" is a name listed by `scripts/tdd suites`. If a level has no suite yet,
  name the framework to add.

  To leave a level out, write a line of its own under the table; scripts/tdd
  check reads it, and the reviewer of the plan decides whether it holds:
    No unit tests: [reason]
    No integration tests: [reason]
    No e2e tests: [reason]           (or for one story: No e2e tests (US2): [reason])
  The same for a scenario or edge case that gets no test and no manual check:
    No test (EC1): [reason]
-->

| Behavior | Level | Suite | Test file | Needs |
|---|---|---|---|---|
| US1 main path | e2e | [@suite] | [path] | [running server, database, … or –] |
| US1/AC1 | [unit / integration / e2e / manual] | [@suite] | [path] | [… or –] |
| EC1 [edge case] | [unit / integration / e2e / manual] | [@suite] | [path] | [… or –] |
