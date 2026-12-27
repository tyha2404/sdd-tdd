"""sdd-tdd: set up spec-driven and test-driven development in a project."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path

from .detect import detect

ID = "sdd-tdd"
HOOK = "scripts/tdd hook"
KEEP = "@sdd-tdd-keep@"  # stands before a path that Spec Kit must not rewrite
# Rules of the project itself, which init adds to ours: they survive every update.
PROJECT = ".specify/project"
PROJECT_FILES = [f"commands/{name}.md" for name in ("tasks", "implement", "converge")] + [
    f"templates/{name}.md" for name in ("spec", "plan", "tasks", "checklist", "constitution")]
START, END = "<!-- sdd-tdd:start -->", "<!-- sdd-tdd:end -->"


class Stop(Exception):
    pass


def specify_command() -> list[str]:
    """The Spec Kit that came with this package, not another one on PATH."""
    return [sys.executable, "-c", "import sys; from specify_cli import main; sys.argv[0] = 'specify'; sys.exit(main())"]


def specify(root: Path, *args: str) -> None:
    done = subprocess.run([*specify_command(), *args], cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise Stop(f"specify {' '.join(args)} failed:\n{done.stdout}{done.stderr}")


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def require_shape(root: Path, name: str, *objects: str, lists: tuple[str, ...] = ()) -> None:
    """Stop before anything is installed if a file of the project cannot be read as we need it."""
    path = root / name
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise Stop(f"{name} is not valid JSON ({error}): fix it, then run sdd-tdd init again") from None
    if not isinstance(data, dict):
        raise Stop(f"{name} must hold a JSON object: fix it, then run sdd-tdd init again")
    for key in objects:
        data = data.get(key, {})
        if not isinstance(data, dict):
            raise Stop(f'"{key}" in {name} must be a JSON object: fix it, then run sdd-tdd init again')
    for key in lists:
        if not isinstance(data.get(key, []), list):
            raise Stop(f'"{key}" in {name} must be a list: fix it, then run sdd-tdd init again')


def keep_ignoring(path: Path, before: str) -> None:
    """Spec Kit writes its .gitignore again: put back what the project added, and leave out the state of workflow runs."""
    now = path.read_text(encoding="utf-8") if path.exists() else ""
    wanted = [*before.splitlines(), "workflows/runs/", "*.lock"]
    missing = [line for line in dict.fromkeys(wanted) if line.strip() and line not in now.splitlines()]
    if missing:
        path.write_text(f"{now.rstrip()}\n\n" + "\n".join(missing) + "\n", encoding="utf-8")


def number_scenarios(spec: str) -> str:
    """Give the samples of the spec template ids, which scripts/tdd check looks for in the tasks."""
    story = scenario = edge_case = 0
    in_edge_cases, lines = False, []
    for line in spec.splitlines():
        if heading := re.match(r"#{1,3} (?:User Story (\d+))?", line):
            story, scenario = int(heading[1] or 0), 0
            in_edge_cases = line.startswith("### Edge Cases")
        elif story and re.match(r"\d+\. \*\*Given\*\*", line):
            scenario += 1
            line = line.replace("**Given**", f"**US{story}/AC{scenario}** **Given**", 1)
        elif in_edge_cases and line.startswith("- "):
            edge_case += 1
            line = f"- **EC{edge_case}** {line[2:]}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Installer:
    """Writes files, and leaves alone those that were changed in the project."""

    def __init__(self, root: Path, force: bool):
        self.root, self.force = root, force
        self.state = root / ".specify/sdd-tdd.json"
        self.known = load(self.state).get("files", {})
        self.lang = load(self.state).get("lang", "en")
        self.files: dict[str, str] = {}
        self.kept: list[str] = []

    def write(self, name: str, text: str, executable: bool = False) -> None:
        path, data = self.root / name, text.encode()
        if path.exists() and not self.force:
            current = path.read_bytes()
            if current != data and digest(current) != self.known.get(name):
                self.kept.append(name)
                if name in self.known:
                    self.files[name] = self.known[name]
                return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if executable:
            path.chmod(0o755)
        self.files[name] = digest(data)

    def save(self) -> None:
        state = {"version": version("sdd-tdd"), "lang": self.lang, "files": self.files}
        self.state.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def changed_files(root: Path) -> list[str]:
    """Files Spec Kit would overwrite that have changes git does not hold yet."""
    done = subprocess.run(
        ["git", "diff", "--name-only", "--relative", "--", ".specify", ".claude/skills", ".agents/skills"],
        cwd=root, capture_output=True, text=True)
    ours = (".specify/memory/", ".specify/tdd.json", ".specify/sdd-tdd.json", ".specify/templates/overrides/", f"{PROJECT}/")
    return [name for name in done.stdout.splitlines() if not name.startswith(ours)] if done.returncode == 0 else []


def ignored_files(root: Path, names: list[str]) -> list[str]:
    done = subprocess.run(["git", "check-ignore", "--", *names], cwd=root, capture_output=True, text=True)
    return done.stdout.splitlines()


def write_block(path: Path, block: str) -> None:
    """Put the workflow section into an agent file, replacing an earlier one."""
    block = f"{START}\n{block.strip()}\n{END}\n"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if START in text and END in text:
        text = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", lambda _: block, text, count=1, flags=re.S)
    else:
        text = f"{text.rstrip()}\n\n{block}" if text.strip() else block
    path.write_text(text, encoding="utf-8")


def project_rules(root: Path) -> dict[str, str]:
    """The project's own additions, by name, such as commands/implement.md."""
    folder = root / PROJECT
    names = sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*.md"))
    unknown = [name for name in names if name not in PROJECT_FILES]
    if unknown:
        raise Stop(f"{PROJECT}/{unknown[0]} would not be used. Files that are: {', '.join(PROJECT_FILES)}")
    return {name: (folder / name).read_text(encoding="utf-8").strip() for name in names}


def add_preset(root: Path, preset: Path, rules: dict[str, str], integration: str) -> None:
    """Install our commands, each with the project's rules after ours and before Spec Kit's own text.

    Spec Kit turns scripts/, memory/ and templates/ in a command into .specify/scripts/ and so on. That is right for its
    own text only, so ours and the project's carry a marker while it renders them.
    """
    with tempfile.TemporaryDirectory(prefix="sdd-tdd-") as folder:
        copy = Path(folder) / ID
        shutil.copytree(preset, copy)
        for path in (copy / "commands").glob("speckit.*.md"):
            body = path.read_text(encoding="utf-8")
            if rule := rules.get(f"commands/{path.name.removeprefix('speckit.')}"):
                body = body.replace("{CORE_TEMPLATE}", f"{rule}\n\n{{CORE_TEMPLATE}}")
            path.write_text(re.sub(r"\b(scripts|memory|templates)/", rf"{KEEP}\1/", body), encoding="utf-8")
        specify(root, "preset", "add", "--dev", str(copy), "--priority", "5")
    rendered = [root / name for name in load(root / f".specify/integrations/{integration}.manifest.json").get("files", {})]
    for path in [*rendered, *(root / f".specify/presets/{ID}").rglob("*")]:
        if path.is_file() and KEEP.encode() in (data := path.read_bytes()):
            path.write_bytes(data.replace(KEEP.encode(), b""))


def set_hook(path: Path, wanted: bool) -> None:
    """Add our reminder to the project's Claude Code settings, or take it out, and leave the rest alone."""
    settings = load(path)
    hooks = settings.get("hooks", {})
    entries = [entry for entry in hooks.get("PreToolUse", []) if HOOK not in json.dumps(entry)]
    if wanted:
        command = {"type": "command", "command": f'"$CLAUDE_PROJECT_DIR"/{HOOK}'}
        entries.append({"matcher": "Edit|Write", "hooks": [command]})
    if entries:
        settings["hooks"] = {**hooks, "PreToolUse": entries}
    elif "PreToolUse" in hooks:
        del hooks["PreToolUse"]
        if not hooks:
            del settings["hooks"]
    if settings != load(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def init(root: Path, integration: str | None, lang: str | None, force: bool, hooks: bool | None = None) -> None:
    if not root.is_dir():
        raise Stop(f"{root} is not a folder")
    if root == Path.home():
        raise Stop("this is your home folder: go to a project first")
    dirty = changed_files(root)
    if dirty and not force:
        raise Stop("these files have uncommitted changes that would be overwritten. "
                   "Commit them, or pass --force:\n  " + "\n  ".join(dirty))
    others = [p.name for p in (root / ".specify/presets").glob("*-tdd") if p.name != ID]
    if others:
        raise Stop(f"the preset {others[0]} is installed and does the same job. "
                   f"Remove it first: sdd-tdd specify preset remove {others[0]}")

    assets = files("sdd_tdd") / "assets"
    text = lambda name: (assets / name).read_text(encoding="utf-8")
    integration = integration or load(root / ".specify/integration.json").get("integration") or "claude"
    settings = root / ".claude/settings.json"
    if hooks and integration != "claude":
        raise Stop("--hooks works with Claude Code only")
    if hooks is not None:
        require_shape(root, ".claude/settings.json", "hooks", lists=("PreToolUse",))
    require_shape(root, ".specify/tdd.json", "suites")
    rules = project_rules(root)
    memory = root / ".specify/memory/constitution.md"
    fresh = not memory.exists() or "[PROJECT_NAME]" in memory.read_text(encoding="utf-8")

    ignore = root / ".specify/.gitignore"
    ignored_before = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
    print(f"Spec Kit ({integration}) ...", flush=True)
    specify(root, "init", "--here", "--force", "--non-interactive", "--ignore-agent-tools", "--integration", integration)
    if (root / f".specify/presets/{ID}").exists():
        specify(root, "preset", "remove", ID)
    add_preset(root, Path(str(assets / "preset")), rules, integration)
    if (root / f".specify/workflows/{ID}").exists():
        specify(root, "workflow", "remove", ID)
    specify(root, "workflow", "add", str(assets / "workflow"), "--dev")
    # Spec Kit notes the folder it copied from, which only exists on this machine.
    registry = root / ".specify/workflows/workflow-registry.json"
    data = load(registry)
    if ID in data.get("workflows", {}):
        data["workflows"][ID]["source"] = ID
        registry.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    (root / ".specify/.workflow-install.lock").unlink(missing_ok=True)
    keep_ignoring(ignore, ignored_before)

    installer = Installer(root, force)
    installer.write("scripts/tdd", text("tdd"), executable=True)
    installer.lang = lang or installer.lang
    installer.write("docs/sdd-tdd.md", text(f"guide.{installer.lang}.md"))
    # Finished overrides rather than preset templates: Spec Kit's scripts need
    # PyYAML to read a preset, which a plain python3 lacks. Every core template
    # gets one, since a missing override falls back to the presets.
    for core in sorted((root / ".specify/templates").glob("*-template.md")):
        body = core.read_text(encoding="utf-8")
        if core.name == "spec-template.md":
            body = number_scenarios(body)
        addendum = assets / "templates" / core.name.replace("-template", "-addendum")
        if (assets / "templates" / core.name).is_file():
            body = text(f"templates/{core.name}")
        elif addendum.is_file():
            body = f"{body.rstrip()}\n\n{addendum.read_text(encoding='utf-8')}"
        if rule := rules.get(f"templates/{core.name.removesuffix('-template.md')}.md"):
            body = f"{body.rstrip()}\n\n{rule}\n"
        installer.write(f".specify/templates/overrides/{core.name}", body)
    installer.save()

    if fresh:
        body = text("constitution.md").replace("{project}", root.name).replace("{date}", date.today().isoformat())
        memory.write_text(body, encoding="utf-8")
    agent_files = [root / name for name in ("CLAUDE.md", "AGENTS.md") if (root / name).exists()]
    main_file = root / ("CLAUDE.md" if integration == "claude" else "AGENTS.md")
    for path in {path.resolve() for path in [*agent_files, main_file]}:  # one may link to the other
        write_block(path, text("agents-block.md"))

    if hooks is not None:
        set_hook(settings, hooks)

    config_path = root / ".specify/tdd.json"
    config = load(config_path)
    if not config.get("suites"):  # a project gets its first suites later than its first init
        found = detect(root)
        config = {**config, "suites": found["suites"], "gate": config.get("gate") or found["gate"]}
        config_path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Installed in {root}\n")
    if config["suites"]:
        print("Test suites (.specify/tdd.json):")
        for name, suite in config["suites"].items():
            print(f"  @{name}: {suite['command']}  [{suite.get('dir', '.')}]")
        print("Gate also runs:" if config.get("gate") else "No linter found for the gate.")
        for entry in config.get("gate", []):
            entry = {"run": entry} if isinstance(entry, str) else entry
            print(f"  {entry['run']}  [{entry.get('dir', '.')}]")
    else:
        print("No test framework found. Add one, then run `sdd-tdd init` again; or let the first feature add it.")
    if installer.kept:
        print("\nKept your own version of (--force replaces it):")
        for name in installer.kept:
            print(f"  {name}")
    skills = ".claude/skills/speckit-implement/SKILL.md"
    names = ["scripts/tdd", "docs/sdd-tdd.md", ".specify/tdd.json", main_file.name, *([".claude/settings.json"] if hooks else [])]
    ignored = ignored_files(root, [*names, *([skills] if (root / skills).exists() else [])])
    if ignored:
        print("\nWarning: .gitignore leaves these out, so nobody else gets them from the repository:")
        for name in ignored:
            print(f"  {name}")
    if not fresh:
        print("\nKept your constitution. The test-first rules apply through the commands; add them there too if you like.")
    print("\nNext: check .specify/tdd.json, commit, then start with /speckit-specify <feature>. Guide: docs/sdd-tdd.md")


def main() -> int:
    if sys.argv[1:2] == ["specify"]:
        return subprocess.run([*specify_command(), *sys.argv[2:]]).returncode
    parser = argparse.ArgumentParser(prog="sdd-tdd", description=__doc__)
    parser.add_argument("--version", action="version", version=version("sdd-tdd"))
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("init", help="install into a project, or update it; safe to run again")
    setup.add_argument("path", nargs="?", default=".", help="project folder (default: this one)")
    setup.add_argument("--integration", help="coding agent, such as claude or codex (default: the project's, else claude)")
    setup.add_argument("--lang", choices=["en", "vi"], help="language of docs/sdd-tdd.md (default: the project's, else en)")
    setup.add_argument("--force", action="store_true", help="also replace files that were changed in the project")
    setup.add_argument("--hooks", action=argparse.BooleanOptionalAction,
                       help="remind Claude Code when it edits code while no test is red (default: leave as it is)")
    commands.add_parser("specify", help="run the bundled Spec Kit CLI, such as: sdd-tdd specify workflow run sdd-tdd")
    args = parser.parse_args()
    try:
        init(Path(args.path).resolve(), args.integration, args.lang, args.force, args.hooks)
    except Stop as stop:
        print(f"sdd-tdd: {stop}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
