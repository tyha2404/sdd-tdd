import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from sdd_tdd.detect import detect


def put(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text if isinstance(text, str) else json.dumps(text))


def sdd(root, *args):
    done = subprocess.run([sys.executable, "-m", "sdd_tdd.cli", *args], cwd=root, capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


def git(root, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=root, check=True, capture_output=True)


def test_detects_a_node_project(tmp_path):
    put(tmp_path, {"package.json": {
        "scripts": {"test": "vitest run", "test:watch": "vitest", "lint": "eslint", "typecheck": "tsc --noEmit",
                    "test:integration": "vitest run --config vitest.integration.config.ts"},
        "devDependencies": {"vitest": "5", "@playwright/test": "1"}}, "node_modules/x/package.json": "{}"})
    found = detect(tmp_path)
    assert {name: suite["command"] for name, suite in found["suites"].items()} == {
        "unit": "vitest run", "integration": "vitest run --config vitest.integration.config.ts", "e2e": "playwright test"}
    assert found["gate"] == ["npm run lint", "npm run typecheck"]


def test_detects_node_test_runner(tmp_path):
    put(tmp_path, {"package.json": {"scripts": {"test": "node -r ts-node/register --test 'src/**/*.test.ts'"}}})
    assert detect(tmp_path)["suites"] == {
        "unit": {"runner": "node", "command": "node -r ts-node/register --test", "all": ["src/**/*.test.ts"]}}


def test_detects_a_repository_with_several_parts(tmp_path):
    put(tmp_path, {
        "api/go.mod": "module x", "core/Cargo.toml": "[workspace]", "core/crates/a/Cargo.toml": "[package]",
        "ml/requirements.txt": "pytest\nruff\n", "web/package.json": {"devDependencies": {"jest": "30"}}})
    found = detect(tmp_path)
    assert {name: suite["dir"] for name, suite in found["suites"].items()} == {
        "api-go": "api", "core-rust": "core", "ml-python": "ml", "web-unit": "web"}
    assert {"dir": "ml", "run": "ruff check ."} in found["gate"]


def test_init_then_update(tmp_path):
    put(tmp_path, {"CLAUDE.md": "# Mine\n", "requirements.txt": "pytest\n"})
    git(tmp_path, "init", "-q")
    code, said = sdd(tmp_path, "init")
    assert code == 0, said
    assert "@python" in said
    skill = (tmp_path / ".claude/skills/speckit-implement/SKILL.md").read_text()
    assert "scripts/tdd red" in skill and "{CORE_TEMPLATE}" not in skill
    assert "Test Strategy" in (tmp_path / ".specify/templates/overrides/plan-template.md").read_text()
    assert tmp_path.name in (tmp_path / ".specify/memory/constitution.md").read_text()
    assert subprocess.run([tmp_path / "scripts/tdd", "suites"], capture_output=True, text=True).stdout.startswith("@python")
    listed = subprocess.run(["grep", "-rlE", "site-packages|src/sdd_tdd", ".", "--exclude-dir=.git"], cwd=tmp_path, capture_output=True, text=True)
    assert not listed.stdout, "a path of this machine leaked into the project"
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "a")

    # What the project changed survives an update.
    mine = {".specify/memory/constitution.md": "# Ours\n", ".specify/tdd.json": '{"suites": {"a": {"runner": "exit", "command": "true"}}}\n',
            "docs/sdd-tdd.md": "ours\n"}
    put(tmp_path, mine)
    code, said = sdd(tmp_path, "init")
    assert code == 0, said
    assert "docs/sdd-tdd.md" in said
    for name, text in mine.items():
        assert (tmp_path / name).read_text() == text
    claude = (tmp_path / "CLAUDE.md").read_text()
    assert claude.startswith("# Mine\n") and claude.count("sdd-tdd:start") == 1

    # Uncommitted edits to installed files are not overwritten silently.
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "b")
    put(tmp_path, {".claude/skills/speckit-plan/SKILL.md": "edited\n"})
    code, said = sdd(tmp_path, "init")
    assert code == 1 and "speckit-plan" in said
    assert sdd(tmp_path, "init", "--force")[0] == 0


@pytest.mark.parametrize("agent, command", [
    ("claude", ".claude/skills/speckit-{}/SKILL.md"), ("codex", ".agents/skills/speckit-{}/SKILL.md"),
    ("gemini", ".gemini/commands/speckit.{}.toml")])
def test_the_commands_name_the_script_where_it_is(tmp_path, agent, command):
    for _ in range(2):  # an update renders the commands again
        code, said = sdd(tmp_path, "init", "--integration", agent)
        assert code == 0, said
        for name in ("tasks", "implement", "converge"):
            text = (tmp_path / command.format(name)).read_text()
            assert "scripts/tdd" in text and ".specify/scripts/tdd" not in text, name
            assert ".specify/scripts/bash/" in text, "Spec Kit's own scripts stay where they are"


@pytest.mark.parametrize("agent, skills", [("codex", ".agents/skills")])
def test_other_agents(tmp_path, agent, skills):
    code, said = sdd(tmp_path, "init", "--integration", agent)
    assert code == 0, said
    assert "scripts/tdd red" in (tmp_path / skills / "speckit-implement/SKILL.md").read_text()
    assert (tmp_path / "AGENTS.md").exists() and not (tmp_path / "CLAUDE.md").exists()


def test_the_plan_step_gets_the_test_strategy(tmp_path):
    assert sdd(tmp_path, "init")[0] == 0
    put(tmp_path, {"specs/001-x/spec.md": "# x\n", ".specify/feature.json": {"feature_directory": "specs/001-x"}})
    done = subprocess.run(["bash", ".specify/scripts/bash/setup-plan.sh", "--json"], cwd=tmp_path, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "## Test Strategy" in (tmp_path / "specs/001-x/plan.md").read_text()


def test_warns_about_ignored_files(tmp_path):
    git(tmp_path, "init", "-q")
    put(tmp_path, {".gitignore": ".claude/\n"})
    code, said = sdd(tmp_path, "init")
    assert code == 0, said
    warning = said.split("Warning: .gitignore")[1]
    assert "speckit-implement" in warning and "scripts/tdd" not in warning


def test_the_guide_language_is_remembered(tmp_path):
    guide = tmp_path / "docs/sdd-tdd.md"
    assert sdd(tmp_path, "init", "--lang", "vi")[0] == 0
    vietnamese = guide.read_text()
    assert "Quy trình" in vietnamese
    assert sdd(tmp_path, "init")[0] == 0
    assert guide.read_text() == vietnamese
    assert sdd(tmp_path, "init", "--lang", "en")[0] == 0
    assert "Development workflow" in guide.read_text()


def test_hooks_are_optional_and_leave_other_settings_alone(tmp_path):
    settings = tmp_path / ".claude/settings.json"
    mine = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "mine"}]}]}, "model": "x"}
    put(tmp_path, {".claude/settings.json": mine})
    assert sdd(tmp_path, "init")[0] == 0
    assert json.loads(settings.read_text()) == mine
    for _ in range(2):
        code, said = sdd(tmp_path, "init", "--hooks")
        assert code == 0, said
    assert settings.read_text().count("scripts/tdd") == 1 and '"mine"' in settings.read_text()
    assert sdd(tmp_path, "init", "--no-hooks")[0] == 0
    assert json.loads(settings.read_text()) == mine
    settings.write_text("{")
    code, said = sdd(tmp_path, "init", "--hooks")
    assert code == 1 and "settings.json" in said
    assert settings.read_text() == "{"


@pytest.mark.parametrize("name, text", [
    (".claude/settings.json", "{"), (".claude/settings.json", "[1]"), (".claude/settings.json", '{"hooks": null}'),
    (".claude/settings.json", '{"hooks": {"PreToolUse": {}}}'),
    (".specify/tdd.json", "{"), (".specify/tdd.json", "[1]"), (".specify/tdd.json", '{"suites": [1]}'),
])
def test_a_broken_file_stops_init_before_it_starts(tmp_path, name, text):
    put(tmp_path, {name: text})
    code, said = sdd(tmp_path, "init", "--hooks")
    assert code == 1 and name in said and "Traceback" not in said, said
    assert [path for path in tmp_path.rglob("*") if path.is_file()] == [tmp_path / name]
    assert (tmp_path / name).read_text() == text


def test_the_project_adds_its_own_rules(tmp_path):
    git(tmp_path, "init", "-q")
    put(tmp_path, {".specify/project/commands/implement.md": "Start the databases first.\n",
                   ".specify/project/templates/plan.md": "## Our Layout\n",
                   ".specify/project/templates/tasks.md": "## Our Paths\n"})
    assert sdd(tmp_path, "init")[0] == 0
    skill = tmp_path / ".claude/skills/speckit-implement/SKILL.md"
    overrides = tmp_path / ".specify/templates/overrides"
    text = skill.read_text()
    assert text.index("scripts/tdd red") < text.index("Start the databases first.") < text.index("## User Input")
    plan = (overrides / "plan-template.md").read_text()
    assert plan.index("## Test Strategy") < plan.index("## Our Layout")
    assert "## Our Paths" in (overrides / "tasks-template.md").read_text()
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "a")

    # Editing a rule and running init again is all it takes, also before a commit.
    put(tmp_path, {".specify/project/commands/implement.md": "Use the staging server.\n",
                   ".specify/project/templates/plan.md": "## New Layout\n"})
    code, said = sdd(tmp_path, "init")
    assert code == 0 and "Kept your own version" not in said, said
    assert "Use the staging server." in skill.read_text() and "Start the databases" not in skill.read_text()
    assert "## New Layout" in (overrides / "plan-template.md").read_text()
    assert (tmp_path / ".specify/project/templates/plan.md").read_text() == "## New Layout\n"


@pytest.mark.parametrize("agent, command", [
    ("claude", ".claude/skills/speckit-implement/SKILL.md"), ("codex", ".agents/skills/speckit-implement/SKILL.md"),
    ("gemini", ".gemini/commands/speckit.implement.toml")])
def test_paths_in_a_project_rule_stay_as_written(tmp_path, agent, command):
    rules = ["Run `scripts/start-db.sh` or ./scripts/new.sh first.", "Mail is in templates/mail/, notes in (memory/notes.md).",
             "See ../../scripts/shared.sh and `.specify/scripts/bash/common.sh`."]
    put(tmp_path, {".specify/project/commands/implement.md": "\n".join(rules) + "\n"})
    for _ in range(2):
        code, said = sdd(tmp_path, "init", "--integration", agent)
        assert code == 0, said
        text = (tmp_path / command).read_text()
        for rule in rules:
            assert rule in text
        assert "`.specify/scripts/bash/check-prerequisites.sh" in text
    left = subprocess.run(["grep", "-rl", "sdd-tdd-keep", "."], cwd=tmp_path, capture_output=True, text=True).stdout
    assert not left, "a marker was left behind"


@pytest.mark.parametrize("name", ["commands/specfy.md", "commands/plan.md", "templates/plan-template.md", "implement.md"])
def test_a_project_rule_that_would_be_ignored_is_refused(tmp_path, name):
    put(tmp_path, {f".specify/project/{name}": "x\n"})
    code, said = sdd(tmp_path, "init")
    assert code == 1 and name in said and "commands/implement.md" in said, said
    assert not (tmp_path / "scripts/tdd").exists()


def test_local_state_of_the_workflow_stays_out_of_git(tmp_path):
    git(tmp_path, "init", "-q")
    ignore = tmp_path / ".specify/.gitignore"
    assert sdd(tmp_path, "init")[0] == 0
    ignore.write_text(ignore.read_text() + "mine/\n")
    assert sdd(tmp_path, "init")[0] == 0
    put(tmp_path, {".specify/workflows/runs/1/state.json": "{}", ".specify/x.lock": "", ".specify/mine/a": ""})
    listed = subprocess.run(["git", "status", "--short", "-uall"], cwd=tmp_path, capture_output=True, text=True).stdout
    assert "workflow.yml" in listed
    assert "runs/" not in listed and ".lock" not in listed and "mine/" not in listed
    assert ignore.read_text().count("workflows/runs/") == 1


def test_the_spec_template_gives_scenarios_and_edge_cases_an_id(tmp_path):
    assert sdd(tmp_path, "init")[0] == 0
    spec = (tmp_path / ".specify/templates/overrides/spec-template.md").read_text()
    assert re.findall(r"^\d\. \*\*(\S+)\*\* \*\*Given\*\*", spec, re.M) == ["US1/AC1", "US1/AC2", "US2/AC1", "US3/AC1"]
    assert re.findall(r"^- \*\*(EC\d+)\*\* ", spec, re.M) == ["EC1", "EC2"]


def test_hooks_need_claude_code(tmp_path):
    code, said = sdd(tmp_path, "init", "--integration", "codex", "--hooks")
    assert code == 1 and "Claude Code" in said
    assert not (tmp_path / ".specify").exists()


def test_both_guides_cover_the_same():
    folder = Path(__file__).parent.parent / "src/sdd_tdd/assets"
    shape = [re.findall(r"^#+(?= )|^```\w*|^\|", (folder / f"guide.{lang}.md").read_text(), re.M) for lang in ("en", "vi")]
    assert shape[0] == shape[1]
