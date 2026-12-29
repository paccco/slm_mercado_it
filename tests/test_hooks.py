import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1] / ".claude" / "hooks"


def blocked(hook: str, tool: str, tool_input: dict, cwd: Path) -> bool:
    event = {"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd)}
    result = subprocess.run(
        [sys.executable, HOOKS / f"{hook}.py"], input=json.dumps(event), text=True, capture_output=True
    )
    assert result.returncode in (0, 2), result.stderr
    return result.returncode == 2


@pytest.fixture
def repo(tmp_path):
    """Crea un repo vacío en la rama que se pida."""

    def create(branch: str) -> Path:
        path = tmp_path / branch.replace("/", "-")
        subprocess.run(["git", "init", "-q", "-b", branch, path], check=True)
        identity = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
        commit = ["commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "x"]
        subprocess.run(["git", *identity, *commit], cwd=path, check=True)
        return path

    return create


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("git push origin main", True),
        ("git push origin feat/x:main", True),
        ("git status\ngit push origin main", True),
        ("git push --force origin feat/x", True),
        ("git push --force-with-lease", True),
        ("git push origin +feat/x", True),
        ("git push origin :feat/x", True),
        ("git push -u origin feat/x", False),
        ("git push", False),
        ("git commit -m x", False),
        ("git log main", False),
    ],
)
def test_guard_git_on_feature_branch(repo, command, expected):
    assert blocked("guard_git", "Bash", {"command": command}, repo("feat/x")) is expected


@pytest.mark.parametrize("command", ["git push", "git push origin HEAD", "git commit -m x"])
def test_guard_git_on_main(repo, command):
    assert blocked("guard_git", "Bash", {"command": command}, repo("main"))


def test_guard_git_follows_dash_c(repo):
    command = {"command": f"git -C {repo('main')} commit -m x"}
    assert blocked("guard_git", "Bash", command, repo("feat/x"))


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("MOTHERDUCK_DATABASE=db_prod uv run slm", True),
        ("export MOTHERDUCK_DATABASE='db_prod'", True),
        ("duckdb md: -c 'drop table db_prod.bronze.t'", True),
        ("MOTHERDUCK_DATABASE=db_dev uv run slm", False),
        ("duckdb md: -c 'select count(*) from db_prod.gold.fct_offers'", False),
        ("grep -rn db_prod contract", False),
    ],
)
def test_guard_prod(tmp_path, command, expected):
    assert blocked("guard_prod", "Bash", {"command": command}, tmp_path) is expected


@pytest.mark.parametrize(
    ("tool", "tool_input", "expected"),
    [
        ("Read", {"file_path": "/repo/.env"}, True),
        ("Read", {"file_path": "/home/x/.aws/credentials"}, True),
        ("Read", {"file_path": "/repo/.env.example"}, False),
        ("Read", {"file_path": "/repo/README.md"}, False),
        ("Grep", {"path": "/repo/.env", "pattern": "x"}, True),
        ("Bash", {"command": "cat .env"}, True),
        ("Bash", {"command": "echo $MOTHERDUCK_TOKEN"}, True),
        ("Bash", {"command": 'curl -H "x: $SLM_API_KEY" http://x'}, True),
        ("Bash", {"command": "ls\nprintenv"}, True),
        ("Bash", {"command": "uv run --env-file .env slm-eval --model x"}, False),
    ],
)
def test_guard_secrets(tmp_path, tool, tool_input, expected):
    assert blocked("guard_secrets", tool, tool_input, tmp_path) is expected


def test_settings_point_to_existing_hooks():
    settings = json.loads((HOOKS.parent / "settings.json").read_text(encoding="utf-8"))
    commands = [h["command"] for event in settings["hooks"].values() for m in event for h in m["hooks"]]
    assert commands
    for command in commands:
        assert (HOOKS / command.rsplit("/", 1)[-1]).is_file()
