import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ASSETS = Path(__file__).resolve().parent.parent / "src/sdd_tdd/assets"


class Project:
    """A folder with scripts/tdd and one active feature."""

    def __init__(self, root: Path):
        self.root, self.feature = root, root / "specs/001-x"
        self.feature.mkdir(parents=True)
        self.write("scripts/tdd", (ASSETS / "tdd").read_text())
        self.write(".specify/feature.json", '{"feature_directory": "specs/001-x"}')
        self.said = ""

    def write(self, name: str, text: str):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def config(self, suites: dict, **more):
        self.write(".specify/tdd.json", json.dumps({"suites": suites, **more}))

    def tdd(self, *args: str) -> bool:
        done = subprocess.run([sys.executable, "scripts/tdd", *args], cwd=self.root, capture_output=True, text=True)
        self.said = done.stdout + done.stderr
        assert "Traceback" not in done.stderr, done.stderr
        return done.returncode == 0

    @property
    def log(self) -> str:
        path = self.feature / "tdd.md"
        return path.read_text() if path.exists() else ""


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path)


def need(program: str):
    return pytest.mark.skipif(not shutil.which(program), reason=f"{program} is not installed")
