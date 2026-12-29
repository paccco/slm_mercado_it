#!/usr/bin/env python3
"""PostToolUse (Edit/Write): ruff format + ruff check --fix en los .py del repo.

Si uv no está instalado, se salta. Si ruff falla, exit 2 y el error le llega a Claude.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from _common import read_event


def main() -> None:
    event = read_event()
    path = Path((event.get("tool_input") or {}).get("file_path", "")).resolve()
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    if path.suffix != ".py" or not path.is_file() or not path.is_relative_to(root) or not shutil.which("uv"):
        return
    for args in (["format", "--quiet"], ["check", "--fix", "--quiet"]):
        result = subprocess.run(
            ["uv", "run", "--quiet", "ruff", *args, str(path)],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=50,
            check=False,
        )
        if result.returncode:
            print(f"ruff en {path}:\n{(result.stdout + result.stderr)[-3000:]}", file=sys.stderr)
            sys.exit(2)


if __name__ == "__main__":
    main()
