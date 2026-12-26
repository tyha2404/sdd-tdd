"""Find the test suites and linters of a project, for .specify/tdd.json."""

import json
import os
import re
import shlex
from pathlib import Path

SKIP = {"node_modules", "vendor", "target", "dist", "build", "out", "venv", "env", "site-packages", "testdata", "fixtures"}
DEPTH = 3


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def folders(root: Path):
    for current, names, _ in os.walk(root):
        folder = Path(current)
        depth = len(folder.relative_to(root).parts)
        names[:] = sorted(n for n in names if n not in SKIP and not n.startswith(".")) if depth < DEPTH else []
        yield folder


def node(folder: Path):
    try:
        package = json.loads(read(folder / "package.json"))
    except ValueError:
        return [], []
    scripts = package.get("scripts") or {}
    deps = {**(package.get("dependencies") or {}), **(package.get("devDependencies") or {})}
    suites, gate = [], []

    def scripted(program: str):
        """Suites with a configuration of their own, such as "test:e2e": "vitest run --config x"."""
        for name, script in scripts.items():
            config = re.search(rf"\b{program}\b.*?(?:--config|-c)[= ]([^\s&|;]+)", script)
            if config and not re.search(r"watch|cov|debug|ui\b", name):
                yield name.split(":")[-1], shlex.quote(config[1].strip("'\""))

    if "vitest" in deps:
        suites.append(("unit", {"runner": "vitest", "command": "vitest run"}))
        for name, config in scripted("vitest"):
            if name != "test":
                suites.append((name, {"runner": "vitest", "command": f"vitest run --config {config}"}))
    elif "jest" in deps or "jest-expo" in deps:
        suites.append(("unit", {"runner": "jest", "command": "jest"}))
        for name, config in scripted("jest"):
            if name != "test":
                suites.append((name, {"runner": "jest", "command": f"jest --config {config}"}))
    else:
        script = scripts.get("test", "")
        if re.match(r"node\s(.*\s)?--test\b", script) and not re.search(r"[&|;]", script):
            words = shlex.split(script)
            last = max(i for i, word in enumerate(words) if word.startswith("--test"))
            suite = {"runner": "node", "command": shlex.join(words[: last + 1])}
            if words[last + 1 :]:
                suite["all"] = words[last + 1 :]
            suites.append(("unit", suite))
    if "@playwright/test" in deps:
        suites.append(("e2e", {"runner": "playwright", "command": "playwright test"}))

    run = "bun run" if (folder / "bun.lock").exists() or (folder / "bun.lockb").exists() else "npm run"
    for names in (("format:check", "fmt:check"), ("lint",), ("typecheck", "type-check", "check-types")):
        name = next((n for n in names if n in scripts), None)
        # A root script that only starts the same script of its packages would run it twice.
        if name and not re.search(r"\s-w\s|--workspace|\s-r\s|turbo|\bnx\b", scripts[name]):
            gate.append(f"{run} {name}")
    return suites, gate


def go(folder: Path):
    gate = ['test -z "$(gofmt -l . | grep -v ^vendor/ | tee /dev/stderr)"', "go vet ./..."]
    if list(folder.glob(".golangci.*")):
        gate.append("golangci-lint run")
    return [("go", {"runner": "go", "command": "go test", "all": ["./..."]})], gate


def cargo(folder: Path):
    return (
        [("rust", {"runner": "cargo", "command": "cargo test", "all": ["--workspace"]})],
        ["cargo fmt --all --check", "cargo clippy --workspace --all-targets -- -D warnings"],
    )


def python(folder: Path):
    text = "\n".join(read(path) for path in [
        folder / "pyproject.toml", folder / "setup.cfg", folder / "tox.ini", *sorted(folder.glob("requirements*.txt"))])
    if (folder / "uv.lock").exists():
        prefix = "uv run "
    elif (folder / "poetry.lock").exists():
        prefix = "poetry run "
    else:
        prefix = ""
    suites, gate = [], []
    if "pytest" in text or (folder / "pytest.ini").exists() or (folder / "conftest.py").exists():
        command = f"{prefix}pytest" if prefix else "python3 -m pytest"
        suites.append(("python", {"runner": "pytest", "command": command}))
    if re.search(r"\bruff\b", text) or (folder / "ruff.toml").exists():
        gate.append(f"{prefix}ruff check .")
    if re.search(r"\[(tool\.)?mypy\]", text):
        gate.append(f"{prefix}mypy .")
    return suites, gate


def detect(root: Path) -> dict:
    suites, gate, done = {}, [], {}
    for folder in folders(root):
        parts = folder.relative_to(root).parts
        for kind, files, finder in (
            ("node", ["package.json"], node),
            ("go", ["go.mod"], go),
            ("cargo", ["Cargo.toml"], cargo),
            ("python", ["pyproject.toml", "setup.py", "requirements.txt", "pytest.ini"], python),
        ):
            if not any((folder / name).is_file() for name in files):
                continue
            # One cargo workspace covers its member crates.
            if kind == "cargo" and any(parent in folder.parents for parent in done.get("cargo", [])):
                continue
            done.setdefault(kind, []).append(folder)
            found, checks = finder(folder)
            where = {"dir": "/".join(parts)} if parts else {}
            for name, suite in found:
                name = "-".join([*parts[-1:], name])
                if name in suites:
                    name = "-".join([*parts, suite["runner"], name.split("-")[-1]])
                suites[name] = {**where, **suite}
            gate += [{**where, "run": run} if where else run for run in checks]
    return {"suites": suites, "gate": gate}
