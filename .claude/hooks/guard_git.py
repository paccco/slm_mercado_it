#!/usr/bin/env python3
"""PreToolUse (Bash): protege main.

Bloquea:
  - git push a main/master (explícito, vía refspec, o sin refspec o con HEAD estando en main)
  - git push forzado o destructivo (--force, --force-with-lease, --mirror, --delete, +rama, :rama)
  - git commit estando en main
"""

import re
import subprocess

from _common import block, read_event

PROTECTED = {"main", "master"}
DESTRUCTIVE = {"-f", "-d", "--mirror", "--delete"}


def current_branch(cwd: str) -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=cwd or None,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def git_commands(cmd: str, cwd: str):
    """Devuelve (argumentos, carpeta) de cada subcomando git."""
    for segment in re.split(r"&&|\|\||[;|\n]", cmd):
        tokens = segment.split()
        if "git" not in tokens:
            continue
        args, directory = tokens[tokens.index("git") + 1 :], cwd
        # salta las opciones globales, tipo `git -C ruta push`
        while args and args[0].startswith("-"):
            if args[0] == "-C" and len(args) > 1:
                directory = args[1].strip("\"'")
            args = args[2:] if args[0] in ("-C", "-c") else args[1:]
        if args:
            yield args, directory


def check_push(args: list[str], cwd: str) -> None:
    flags = [a for a in args if a.startswith("-")]
    refspecs = [a for a in args if not a.startswith("-")][1:]  # el primero es el remoto
    if any(f in DESTRUCTIVE or f.startswith("--force") for f in flags) or any(
        r.startswith(("+", ":")) for r in refspecs
    ):
        block("push forzado o destructivo. Hazlo tú a mano si de verdad hace falta.")
    targets = {r.split(":")[-1].removeprefix("refs/heads/") for r in refspecs}
    if targets & PROTECTED:
        block("push directo a main. Abre un PR.")
    if (not refspecs or "HEAD" in targets) and current_branch(cwd) in PROTECTED:
        block("estás en main: crea una rama y haz push de esa rama.")


def main() -> None:
    event = read_event()
    if event.get("tool_name") != "Bash":
        return
    cmd = (event.get("tool_input") or {}).get("command", "")
    for (sub, *rest), cwd in git_commands(cmd, event.get("cwd", "")):
        if sub == "push":
            check_push(rest, cwd)
        elif sub == "commit" and current_branch(cwd) in PROTECTED:
            block("no se commitea en main. Crea una rama (git switch -c feat/...) desde dev.")


if __name__ == "__main__":
    main()
