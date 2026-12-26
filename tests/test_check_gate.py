import json
import os
import subprocess
import sys

import pytest

UNIT = "- [X] T010 [US1] Test (unit): a in x\n"
INTEGRATION = "- [X] T012 [US1] Test (integration): b in y\n"
E2E = "- [X] T014 [US1] Test (e2e): c in z\n"
ALL = UNIT + INTEGRATION + E2E
PY = {"py": {"runner": "pytest", "command": f"{sys.executable} -m pytest"}}


def row(task, step, command="@py a"):
    return f"| {task} | {step} | 2026-01-01 00:00 | `{command}` | 0 passed, 1 failed |\n"


def cycles(*tasks):
    return "".join(row(t, "RED") + row(t, "GREEN") for t in tasks)


@pytest.fixture
def feature(project):
    def make(tasks, log=cycles("T010", "T012", "T014"), plan=""):
        for name, text in (("tasks.md", tasks), ("tdd.md", log), ("plan.md", plan)):
            (project.feature / name).write_text(text)
        return project
    return make


@pytest.mark.parametrize("tasks, log, plan, complaint", [
    (ALL, cycles("T010", "T012", "T014"), "", None),
    (ALL, cycles("T012", "T014") + row("T010", "RED"), "", "T010 has no GREEN"),
    (ALL, cycles("T012", "T014"), "", "T010 has no RED"),
    (ALL, cycles("T010", "T012", "T014") + row("T010", "RED"), "", "T010 has no GREEN run after its last RED"),
    (ALL, cycles("T012", "T014") + row("T010", "RED") + row("T010", "GREEN", "@py other"), "", "T010 has no GREEN"),
    (ALL + "- [ ] T010 [US1] Test (unit): a\n", cycles("T010", "T012", "T014"), "", "T010 is still open"),
    (ALL + "- [X] T016 [P] [US1] Test (unit): d\n", cycles("T010", "T012", "T014"), "", "T016 has no RED"),
    (ALL + "- [X] T010 [US1] Test: a\n", cycles("T010", "T012", "T014"), "", "T010 has no level"),
    ("- [X] T011 Implement a\n", "", "", "no \"Test (level):\" task"),
    (UNIT + E2E, cycles("T010", "T014"), "", "no integration test"),
    (UNIT + E2E, cycles("T010", "T014"), "No integration tests: [reason]\n", "no integration test"),
    (UNIT + E2E, cycles("T010", "T014"), "No integration tests:\nNext line\n", "no integration test"),
    (UNIT + E2E, cycles("T010", "T014"), "No integration tests: nothing to integrate\n", None),
    (ALL + "- [X] T020 [US2] Implement e\n", cycles("T010", "T012", "T014"), "", "US2 has no e2e test"),
    (ALL + "- [X] T020 [US2] Implement e\n", cycles("T010", "T012", "T014"), "No e2e tests (US2): OS dialog\n", None),
    (UNIT + INTEGRATION, cycles("T010", "T012"), "No e2e tests (US2): OS dialog\n", "no e2e test"),
    (UNIT + INTEGRATION, cycles("T010", "T012"), "No e2e tests: nothing visible changes\n", None),
])
def test_check(feature, tasks, log, plan, complaint):
    p = feature(tasks, log, plan)
    assert p.tdd("check") == (complaint is None), p.said
    assert complaint is None or complaint in p.said


SPEC = """### User Story 1 - Cart
1. **US1/AC1** **Given** a cart, **When** I pay, **Then** I get a receipt
### Edge Cases
<!-- - **EC9** a sample -->
- **EC1** What happens when the cart is empty?
- **EC10**: What happens when the card is refused?
## Requirements
- **FR-001** no scenario
"""
COVERED = ALL.replace("a in x", "US1/AC1 a in x").replace("b in y", "EC1 b in y").replace("c in z", "US1 main path, EC10 in z")


@pytest.mark.parametrize("spec, tasks, plan, complaint", [
    (SPEC, COVERED, "", None),
    (SPEC, COVERED.replace("EC1 ", ""), "", "EC1 has no test"),
    (SPEC, COVERED.replace("US1/AC1", ""), "", "US1/AC1 has no test"),
    (SPEC, COVERED.replace("EC1 ", "") + "- [X] T020 Implement EC1\n", "", "EC1 has no test"),
    (SPEC, COVERED.replace("EC1 ", "") + "- [X] T020 [P] Characterize: EC1 in x\n", "", None),
    (SPEC, COVERED.replace("EC1 ", ""), "| EC1 empty cart | manual | - |\n", None),
    (SPEC, COVERED.replace("EC1 ", ""), "| EC10 refused | manual | - |\n", "EC1 has no test"),
    (SPEC, COVERED.replace("EC1 ", ""), "| EC1 empty cart | unit | manual.py |\n", "EC1 has no test"),
    (SPEC, COVERED.replace("EC1 ", ""), "No test (EC1): the shop closes the cart\n", None),
    (SPEC, COVERED.replace("EC1 ", ""), "No test (EC1): [reason]\n", "EC1 has no test"),
    (SPEC.replace("**EC1** ", ""), COVERED, "", "without an id: What happens when the cart is empty?"),
    (SPEC.replace("**US1/AC1** ", ""), COVERED, "", "without an id: **Given** a cart"),
    (SPEC.replace("**EC10**", "**EC1**"), COVERED, "", "EC1 is used twice"),
    ("### Edge Cases\n- What happens when the cart is empty?\n", ALL, "", None),  # written before there were ids
])
def test_every_scenario_and_edge_case_has_a_test(feature, spec, tasks, plan, complaint):
    p = feature(tasks, plan=plan)
    (p.feature / "spec.md").write_text(spec)
    assert p.tdd("check") == (complaint is None), p.said
    assert complaint is None or complaint in p.said


@pytest.mark.parametrize("config", ["[1]", '{"suites": [1]}', '{"suites": null}', '{"suites": {"a": 1}}'])
def test_a_config_of_the_wrong_shape_is_explained(project, config):
    project.write(".specify/tdd.json", config)
    assert not project.tdd("suites")
    assert ".specify/tdd.json" in project.said


def test_gate_runs_setup_linters_and_suites(feature):
    p = feature(ALL)
    p.write("test_a.py", "import os\n\ndef test_f():\n    assert os.environ['DB_URL'] == 'a b'\n")
    p.config(PY, setup="export DB_URL='a b'", gate=['test "$DB_URL" = "a b"', {"dir": "specs", "run": "test -d 001-x"}])
    assert p.tdd("gate"), p.said
    assert "gate passed (1 tests)" in p.said


@pytest.mark.parametrize("config, complaint", [
    ({"gate": ["false"]}, "gate failed: false"),
    ({"setup": "false"}, "gate failed: setup"),
    ({"skip_patterns": ["skipping: DB"]}, "skipped itself"),
    ({}, "gate failed: suite py"),
])
def test_gate_fails(feature, config, complaint):
    p = feature(ALL)
    p.write("test_a.py", "def test_f():\n    print('skipping: DB_URL')\n    assert 0\n")
    p.config(PY, **config)
    assert not p.tdd("gate")
    assert complaint in p.said, p.said


def test_gate_needs_a_suite_that_runs_tests(feature):
    p = feature(ALL)
    p.config(PY)
    assert not p.tdd("gate")
    assert "gate failed" in p.said
    p.config({})
    assert not p.tdd("gate")
    assert "no test suite yet" in p.said


def test_problems_are_explained(project):
    p = project
    p.config(PY)
    for args, complaint in [
        (["red", "a"], "usage"), (["red", "T001"], "name the test"), (["red", "T001", "@no", "a"], "Suites: @py"),
    ]:
        assert not p.tdd(*args)
        assert complaint in p.said
    p.write(".specify/feature.json", "{}")
    assert not p.tdd("red", "T001", "test_a.py")
    assert "speckit-specify" in p.said
    p.write(".specify/tdd.json", "{")
    assert not p.tdd("suites")
    assert "not valid JSON" in p.said


def test_local_tools_are_found(project):
    p = project
    p.write("web/node_modules/.bin/mytest", "#!/bin/sh\nexit 1\n")
    (p.root / "web/node_modules/.bin/mytest").chmod(0o755)
    p.config({"x": {"dir": "web", "runner": "exit", "command": "mytest"}})
    assert p.tdd("red", "T001", "a"), p.said
    p.config({"x": {"runner": "exit", "command": "no-such-tool-here"}})
    assert not p.tdd("red", "T001", "a")
    assert "not installed" in p.said


def test_gate_without_a_feature(project):
    """What CI runs: Spec Kit keeps feature.json out of git."""
    p = project
    (p.root / ".specify/feature.json").unlink()
    p.write("test_a.py", "def test_f():\n    pass\n")
    p.config(PY, gate=["echo linted"])
    assert not p.tdd("gate")
    assert "--no-feature" in p.said
    assert p.tdd("gate", "--no-feature"), p.said
    assert "linted" in p.said and "gate passed (1 tests)" in p.said
    assert not p.tdd("gate", "--nonsense")


def test_a_bug_fix_is_logged_without_a_feature(project):
    p = project
    (p.root / ".specify/feature.json").unlink()
    p.config(PY)
    p.write("test_a.py", "def test_f():\n    assert 0\n")
    assert not p.tdd("green", "BUG-12", "test_a.py")
    assert "no red run" in p.said
    assert p.tdd("red", "BUG-12", "test_a.py"), p.said
    p.write("test_a.py", "def test_f():\n    assert 1  # fixed\n")
    assert not p.tdd("gate", "--no-feature")
    assert "BUG-12 has no GREEN" in p.said
    assert p.tdd("green", "BUG-12", "test_a.py"), p.said
    log = (p.root / "specs/bugs/BUG-12.md").read_text()
    assert "| BUG-12 | RED |" in log and "| BUG-12 | GREEN |" in log
    assert p.tdd("gate", "--no-feature"), p.said
    assert not p.tdd("red", "../BUG-1", "test_a.py")
    assert "usage" in p.said


def hook(p, name, session="s1"):
    call = {"session_id": session, "tool_name": "Edit", "tool_input": {"file_path": str(p.root / name)}}
    done = subprocess.run([sys.executable, "scripts/tdd", "hook"], cwd=p.root, input=json.dumps(call), capture_output=True,
                          text=True, env={**os.environ, "TMPDIR": str(p.root)})
    assert done.returncode == 0 and not done.stderr, done.stderr
    return json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.stdout else ""


def test_hook_reminds_once_when_no_test_is_red(feature):
    p = feature(ALL)
    for name in ("test_a.py", "src/a.test.ts", "tests/helper.py", "README.md", ".specify/x.py", "../elsewhere.py"):
        assert not hook(p, name), name
    assert "scripts/tdd red" in hook(p, "src/a.py")
    assert not hook(p, "src/a.py"), "it repeats itself"
    assert hook(p, "src/a.py", "s2")
    (p.feature / "tdd.md").write_text(cycles("T010") + row("T012", "RED"))
    assert not hook(p, "src/a.py", "s3"), "a test is red: this is the time to write code"
    (p.feature / "tdd.md").write_text(cycles("T010", "T012"))
    assert hook(p, "src/a.py"), "the next behavior needs its own test"


def test_hook_never_gets_in_the_way(project):
    done = subprocess.run([sys.executable, "scripts/tdd", "hook"], cwd=project.root, input="not json", capture_output=True, text=True)
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
