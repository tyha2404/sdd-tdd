"""scripts/tdd mutate: break the changed lines on purpose, and see whether a test notices."""

import json
import os
import signal
import subprocess
import sys
import time

import pytest
from conftest import need

PY = {"py": {"runner": "pytest", "command": f"{sys.executable} -m pytest"}}
OLD = "def old(n):\n    return n > 5\n"
AGE = "def adult(age):\n    return age >= 18\n"
WEAK = "from a import adult\n\ndef test_adult():\n    assert adult(30)\n"
STRONG = WEAK + "    assert adult(18)\n    assert not adult(17)\n"


def git(p, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
                   cwd=p.root, check=True, capture_output=True)


@pytest.fixture
def repo(project):
    """old() is committed without a test; what a test then writes is the change."""
    project.config(PY)
    project.write(".gitignore", "__pycache__/\n.pytest_cache/\n")
    project.write("a.py", OLD)
    git(project, "init", "-q", "-b", "main")
    git(project, "add", ".")
    git(project, "commit", "-qm", "start")
    return project


def test_a_change_no_test_notices_is_reported(repo):
    p = repo
    p.write("a.py", OLD + AGE)
    p.write("test_a.py", WEAK)
    assert not p.tdd("mutate")
    assert "a.py:4" in p.said and "return age > 18" in p.said, p.said
    assert "a.py:2" not in p.said, "a line that did not change"
    assert (p.root / "a.py").read_text() == OLD + AGE

    p.write("test_a.py", STRONG)
    assert p.tdd("mutate"), p.said
    assert "1 of 1" in p.said
    assert (p.root / "a.py").read_text() == OLD + AGE


def test_new_files_and_commits_since_a_branch(repo):
    p = repo
    git(p, "checkout", "-qb", "feature")
    p.write("b.py", AGE)
    p.write("test_a.py", WEAK.replace("from a", "from b"))
    assert not p.tdd("mutate")
    assert "b.py:2" in p.said, p.said
    git(p, "add", ".")
    git(p, "commit", "-qm", "feature")
    assert not p.tdd("mutate")
    assert "--since" in p.said, p.said
    assert not p.tdd("mutate", "--since", "main")
    assert "b.py:2" in p.said, p.said
    assert not p.tdd("mutate", "--since", "nowhere")
    assert "nowhere" in p.said


def test_only_code_in_the_language_of_the_suite(repo):
    p = repo
    p.config({**PY, "any": {"runner": "exit", "command": "true"}})
    p.write("test_a.py", STRONG)
    p.write("web.ts", "export const adult = (age: number) => age >= 18;\n")
    assert not p.tdd("mutate", "@py")
    assert "no code of @py changed" in p.said and "web.ts" in p.said, p.said

    p.write("a.py", OLD + AGE)
    assert p.tdd("mutate", "@py"), p.said
    assert "1 of 1" in p.said, p.said

    assert not p.tdd("mutate", "@any")
    assert "web.ts:1" in p.said, "a command can test any language: " + p.said


def test_text_comments_and_tests_are_left_alone(repo):
    p = repo
    p.write("a.py", OLD + 'def text():\n    """a > b and c"""\n    return "x == y"  # n < 1\n')
    p.write("test_a.py", "from a import text\n\ndef test_text():\n    assert text() == 'x == y'\n")
    assert p.tdd("mutate"), p.said
    assert "nothing to break" in p.said


def test_the_tests_must_pass_first(repo):
    p = repo
    p.write("a.py", OLD + AGE)
    p.write("test_a.py", WEAK + "    assert 0\n")
    assert not p.tdd("mutate")
    assert "pass first" in p.said, p.said


def test_an_endless_loop_counts_as_noticed(repo):
    p = repo
    p.write("a.py", "def count(n):\n    i = 0\n    while i < n:\n        i = i + 1\n    return i\n")
    p.write("test_a.py", "from a import count\n\ndef test_count():\n    assert count(3) == 3\n")
    p.config(PY, mutate_timeout=4)
    assert p.tdd("mutate"), p.said
    assert (p.root / "a.py").read_text().count("i + 1") == 1


def test_a_long_change_is_sampled(repo):
    p = repo
    p.write("a.py", "".join(f"def f{i}(n):\n    return n > 1{i}\n" for i in range(9)))
    p.write("test_a.py", "def test_x():\n    pass\n")
    assert not p.tdd("mutate", "--max", "2")
    assert "2 of 9" in p.said, p.said
    assert not p.tdd("mutate", "--max", "no")
    assert "usage" in p.said


def test_a_removed_call_and_a_reversed_condition(repo):
    p = repo
    p.write("a.py", "def save(items, item, quiet):\n    if quiet:\n        return\n    items.append(item)\n")
    p.write("test_a.py", "from a import save\n\ndef test_save():\n    save([], 1, True)\n    save([], 1, False)\n")
    assert not p.tdd("mutate")
    assert "if not (quiet):" in p.said and "without this line" in p.said, p.said


def start_slow_mutant(p):
    """A run that is busy with a mutant, and the text of the file before it."""
    p.write("a.py", OLD + AGE)
    p.write("test_a.py", "import time\nfrom a import adult\n\ndef test_a():\n    if not adult(18):\n        time.sleep(60)\n")
    running = subprocess.Popen([sys.executable, "scripts/tdd", "mutate"], cwd=p.root, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
    for _ in range(200):
        if (p.root / "a.py").read_text() != OLD + AGE:
            return running
        time.sleep(0.1)
    running.kill()
    raise AssertionError("no mutant was written")


@pytest.mark.parametrize("how", [signal.SIGINT, signal.SIGTERM])
def test_stopping_it_puts_the_code_back(repo, how):
    running = start_slow_mutant(repo)
    running.send_signal(how)
    running.wait(20)
    assert (repo.root / "a.py").read_text() == OLD + AGE


# Runs mutate and stops it at one exact moment, which a signal from outside hits only now and then.
STOP_AT = """
import os, runpy, signal, sys, threading
moment, whole = sys.argv.pop(1), open("a.py").read()
def trace(frame, event, arg):
    now = open("a.py").read()
    name, broken = frame.f_code.co_name, now != whole
    if {"half written": now == "", "put back": broken and name == "restore",
        "tests started": broken and name == "stream" and "process" in frame.f_locals,
        "timer started": broken and name == "stream" and threading.active_count() > 1}[moment]:
        sys.settrace(None)
        print("stopped", flush=True)
        os.kill(os.getpid(), signal.SIGTERM)
    return trace
sys.argv = ["scripts/tdd", "mutate"]
sys.settrace(trace)
runpy.run_path("scripts/tdd", run_name="__main__")
"""


@pytest.mark.parametrize("moment", ["half written", "put back"])
def test_no_moment_to_stop_it_harms_the_code(repo, moment):
    repo.write("a.py", OLD + AGE)
    repo.write("test_a.py", STRONG)
    done = subprocess.run([sys.executable, "-c", STOP_AT, moment], cwd=repo.root, capture_output=True, text=True, timeout=60)
    assert (repo.root / "a.py").read_text() == OLD + AGE, done.stdout + done.stderr
    assert "Traceback" not in done.stderr, done.stderr
    assert ("stopped" in done.stdout) == (moment == "put back"), "the code must never be half written"
    assert not [f.name for f in (repo.root / ".specify").iterdir() if "mutant" in f.name]


@pytest.mark.parametrize("moment", ["tests started", "timer started"])
def test_stopping_it_stops_the_tests_too(repo, moment):
    repo.write("a.py", OLD + AGE)
    repo.write("test_a.py", "import time\ntime.sleep(2)\nopen('runs', 'a').write('x')\n")
    # Prints nothing, since a runner that does would die by itself, of the closed pipe.
    repo.config({"own": {"runner": "exit", "command": f"{sys.executable} test_a.py"}})
    done = subprocess.run([sys.executable, "-c", STOP_AT, moment], cwd=repo.root, capture_output=True, text=True, timeout=20)
    assert "stopped" in done.stdout and "Traceback" not in done.stderr, done.stdout + done.stderr
    assert (repo.root / "a.py").read_text() == OLD + AGE
    time.sleep(5)
    assert (repo.root / "runs").read_text() == "x", "only the run before the first change may finish"


def test_the_next_run_puts_the_code_back_after_a_crash(repo):
    p = repo
    running = start_slow_mutant(p)
    assert not p.tdd("mutate")
    assert "is running" in p.said, p.said
    running.kill()
    running.wait(20)
    assert (p.root / "a.py").read_text() != OLD + AGE
    p.write("test_a.py", STRONG)
    assert p.tdd("gate", "--no-feature"), p.said
    assert "put a.py back" in p.said
    assert (p.root / "a.py").read_text() == OLD + AGE


def test_a_crash_never_overwrites_a_later_edit(repo):
    p = repo
    running = start_slow_mutant(p)
    running.kill()
    running.wait(20)
    p.write("a.py", "mine = 1\n")
    assert not p.tdd("mutate")
    assert (p.root / "a.py").read_text() == "mine = 1\n"
    assert "a.py" in p.said and OLD + AGE in "".join(
        f.read_text() for f in (p.root / ".specify").iterdir() if f.is_file() and "mutant" in f.name)


@need("go")
def test_go(repo):
    p = repo
    p.config({"go": {"runner": "go", "command": "go test", "all": ["./..."]}})
    p.write("go.mod", "module x\n\ngo 1.21\n")
    p.write("a.go", 'package x\n\nfunc Adult(age int) bool {\n\treturn age >= 18\n}\n\nfunc Hi(n string) string {\n\treturn "hi " + n\n}\n')
    p.write("a_test.go", 'package x\n\nimport "testing"\n\nfunc TestAdult(t *testing.T) {\n\tif !Adult(30) || Hi("a") != "hi a" {\n'
            '\t\tt.Fatal("no")\n\t}\n}\n')
    assert not p.tdd("mutate")
    assert "a.go:4" in p.said and "return age > 18" in p.said, p.said
    assert "1 did not compile" in p.said, p.said


@need("node")
def test_node(repo):
    p = repo
    p.config({"js": {"runner": "node", "command": "node --test"}})
    p.write("a.mjs", "export const f = (a, b) => {\n  if (a && b) {\n    return true;\n  }\n  return false;\n};\n")
    p.write("a.test.mjs", "import test from 'node:test';\nimport assert from 'node:assert';\nimport { f } from './a.mjs';\n"
            "test('f', () => { assert.equal(f(1, 1), true); assert.equal(f(0, 0), false); });\n")
    assert not p.tdd("mutate")
    assert "if (a || b) {" in p.said and "3 of 4" in p.said, p.said


@need("cargo")
def test_cargo(repo):
    p = repo
    p.config({"rust": {"runner": "cargo", "command": "cargo test"}})
    p.write(".gitignore", "target/\nCargo.lock\n")
    p.write("Cargo.toml", '[package]\nname = "x"\nversion = "0.1.0"\nedition = "2021"\n')
    code = "pub fn adult(age: u32) -> bool {\n    age >= 18\n}\n\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn t() {\n"
    p.write("src/lib.rs", code + "        assert!(super::adult(30) == true);\n    }\n}\n")
    assert not p.tdd("mutate")
    assert "src/lib.rs:2" in p.said and "0 of 1" in p.said, p.said
    assert p.tdd("gate", "--no-feature"), "cargo kept the broken build: " + p.said


def test_without_git(project):
    project.config(PY)
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(project.root.parent)}
    done = subprocess.run([sys.executable, "scripts/tdd", "mutate"], cwd=project.root, capture_output=True, text=True, env=env)
    assert done.returncode == 1 and "git" in done.stderr and "Traceback" not in done.stderr
    assert json.loads((project.root / ".specify/tdd.json").read_text())
