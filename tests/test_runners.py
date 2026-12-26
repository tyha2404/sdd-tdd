"""Every runner against the real framework: red, green, and what must be refused."""

import os
import subprocess
import sys

import pytest
from conftest import need

npm = pytest.mark.skipif(not os.environ.get("SDD_TDD_NPM"), reason="set SDD_TDD_NPM=1 to install packages from npm")


def walk(p, good, bad, broken, args, suite, missing):
    """The life of one test: does not load, fails, passes; then a name that matches nothing."""
    broken()
    assert not p.tdd("red", "T001", *args), p.said
    assert "not implemented" in p.said or "NotImplementedError" in p.said or "todo!()" in p.said, p.said
    bad()
    assert not p.tdd("green", "T001", *args)
    assert "no red run" in p.said
    assert p.tdd("red", "T001", *args), p.said
    assert "0 passed, 1 failed" in p.log
    assert not p.tdd("green", "T001", *args)
    assert "still red" in p.said, p.said
    good()
    assert p.tdd("green", "T001", *args), p.said
    assert "1 passed, 0 failed" in p.log
    assert not p.tdd("red", "T002", *args)
    assert "already passes" in p.said, p.said
    assert not p.tdd("red", "T003", *missing)
    assert "no test ran" in p.said or "did not accept" in p.said, p.said


def test_pytest(project):
    p = project
    p.config({"py": {"runner": "pytest", "command": f"{sys.executable} -m pytest"}})
    p.write("test_a.py", "from a import f\n\ndef test_f():\n    assert f() == 1\n\ndef test_other():\n    pass\n")
    walk(
        p, lambda: p.write("a.py", "def f():\n    return 1  # right\n"),
        lambda: p.write("a.py", "def f():\n    raise NotImplementedError\n"), lambda: None,
        ["test_a.py::test_f"], "py", ["test_a.py", "-k", "nothing"])


def test_pytest_refuses_a_skipped_test(project):
    p = project
    p.config({"py": {"runner": "pytest", "command": f"{sys.executable} -m pytest"}})
    p.write("test_a.py", "import pytest\n\ndef test_f():\n    assert 0\n\ndef test_db():\n    pytest.skip('no db')\n")
    assert not p.tdd("red", "T001", "test_a.py")
    assert "skipped" in p.said and not p.log


@need("go")
def test_go(project):
    p = project
    p.config({"go": {"runner": "go", "command": "go test"}})
    p.write("go.mod", "module x\n\ngo 1.21\n")
    p.write("a_test.go", 'package x\n\nimport "testing"\n\nfunc TestF(t *testing.T) {\n\tt.Run("sub", func(t *testing.T) {'
            '\n\t\tif F() != 1 {\n\t\t\tt.Fatal("not one")\n\t\t}\n\t})\n}\n\nfunc TestFar(t *testing.T) {}\n')
    walk(
        p, lambda: p.write("a.go", "package x\n\nfunc F() int { return 1 }\n"),
        lambda: p.write("a.go", "package x\n\nfunc F() int { return 0 }\n"),
        lambda: p.write("a.go", "package x\n"),
        [".", "-run", "TestF$|TestNone$"], "go", [".", "-run", "Nothing"])


@need("go")
def test_go_refuses_a_skipped_test(project):
    p = project
    p.config({"go": {"runner": "go", "command": "go test"}})
    p.write("go.mod", "module x\n\ngo 1.21\n")
    p.write("a_test.go", 'package x\n\nimport "testing"\n\nfunc TestF(t *testing.T) { t.Skip("no db") }\n')
    assert not p.tdd("red", "T001", ".")
    assert "no test ran" in p.said


@need("cargo")
def test_cargo(project):
    p = project
    p.config({"rust": {"runner": "cargo", "command": "cargo test"}})
    p.write("Cargo.toml", '[package]\nname = "x"\nversion = "0.1.0"\nedition = "2021"\n')
    tests = "\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn is_one() { assert_eq!(super::f(), 1); }\n}\n"
    walk(
        p, lambda: p.write("src/lib.rs", "pub fn f() -> i32 { 1 }\n" + tests),
        lambda: p.write("src/lib.rs", "pub fn f() -> i32 { todo!() }\n" + tests),
        lambda: p.write("src/lib.rs", tests),
        ["is_one"], "rust", ["nothing"])


@need("node")
def test_node(project):
    p = project
    p.config({"unit": {"runner": "node", "command": "node --test"}})
    p.write("package.json", '{"type": "module"}')
    p.write("a.test.js", "import test from 'node:test';\nimport assert from 'node:assert';\nimport { f } from './a.js';\n"
            "test('is one', () => assert.equal(f(), 1));\n")
    walk(
        p, lambda: p.write("a.js", "export const f = () => 1;\n"), lambda: p.write("a.js", "export const f = () => 0;\n"),
        lambda: None, ["a.test.js"], "unit", ["--test-name-pattern=nothing", "a.test.js"])


def npm_install(p, *packages):
    subprocess.run(["npm", "install", "--silent", "--no-audit", "--no-fund", *packages], cwd=p.root, check=True)


@npm
@pytest.mark.parametrize("runner, command", [("vitest", "vitest run"), ("jest", "jest")])
def test_vitest_and_jest(project, runner, command):
    p = project
    esm = runner == "vitest"
    p.write("package.json", '{"type": "module"}' if esm else "{}")
    npm_install(p, runner)
    p.config({"unit": {"runner": runner, "command": command}})
    head = "import { test, expect } from 'vitest';\nimport { f } from './a.js';\n" if esm else "const { f } = require('./a.js');\n"
    p.write("a.test.js", head + "test('is one', () => expect(f()).toBe(1));\ntest('other', () => {});\n")
    export = "export const f" if esm else "exports.f"
    walk(
        p, lambda: p.write("a.js", f"{export} = () => 1;\n"), lambda: p.write("a.js", f"{export} = () => 0;\n"),
        lambda: None, ["a.test.js", "-t", "is one"], "unit", ["a.test.js", "-t", "nothing"])
    assert not p.tdd("red", "T004", "no-such-file.test.js")
    assert "no test ran" in p.said, p.said


@npm
def test_playwright(project):
    """Without a browser: tests that ask for no page do not start one."""
    p = project
    p.write("package.json", "{}")
    npm_install(p, "@playwright/test")
    p.config({"e2e": {"runner": "playwright", "command": "playwright test"}})
    p.write("a.spec.js", "const { test, expect } = require('@playwright/test');\nconst { f } = require('./a.js');\n"
            "test('is one', () => { expect(f()).toBe(1); });\ntest('other', () => {});\n")
    p.write("a.js", "exports.f = () => 0;\n")
    args = ["a.spec.js", "-g", "is one"]
    assert p.tdd("red", "T001", *args), p.said
    p.write("a.js", "exports.f = () => 1;\n")
    assert p.tdd("green", "T001", *args), p.said
    assert not p.tdd("red", "T002", "a.spec.js", "-g", "nothing")
    assert "no test ran" in p.said, p.said
    (p.root / "a.js").unlink()
    assert not p.tdd("red", "T003", *args)
    assert "could not run" in p.said, p.said


def test_junit_and_exit(project):
    p = project
    p.config({"j": {"runner": "junit", "command": f"{sys.executable} -m pytest --junitxml={{report}}"},
              "x": {"runner": "exit", "command": f"{sys.executable} -m pytest"}})
    p.write("test_a.py", "def test_f():\n    assert 0\n")
    assert not p.tdd("red", "T001", "test_a.py")
    assert "@j @x" in p.said
    assert p.tdd("red", "T001", "@j", "test_a.py") and p.tdd("red", "T001", "@x", "test_a.py"), p.said
    p.write("test_a.py", "def test_f():\n    assert 1  # now\n")
    assert p.tdd("green", "T001", "@j", "test_a.py") and p.tdd("green", "T001", "@x", "test_a.py"), p.said
