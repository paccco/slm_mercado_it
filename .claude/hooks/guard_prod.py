#!/usr/bin/env python3
"""PreToolUse (Bash): impide escribir en producción (db_prod).

Bloquea:
  - lanzar algo con MOTHERDUCK_DATABASE=db_prod (la variable que elige dónde escribe el proceso)
  - comandos que mezclen db_prod con SQL de escritura

Mira el texto del comando: no ve lo que haga por dentro un script ni el valor que haya en .env.
"""

import re

from _common import block, read_event

DATABASE_PROD = re.compile(r"\bmotherduck_database\b[\"']?\s*[=:,\]]+\s*[\"']?(md:)?db_prod\b")
PROD = re.compile(r"\bdb_prod\b")
RUNS_SQL = re.compile(r"\b(duckdb|python3?|uv\s+run|md:)")
WRITE_SQL = re.compile(
    r"\b(insert|update|delete|merge|drop|create|alter|truncate|copy|attach|detach|"
    r"install|load|checkpoint|vacuum|grant|revoke|comment)\b"
)


def main() -> None:
    event = read_event()
    if event.get("tool_name") != "Bash":
        return
    cmd = (event.get("tool_input") or {}).get("command", "").lower()
    if DATABASE_PROD.search(cmd):
        block("MOTHERDUCK_DATABASE apunta a db_prod. Trabaja con db_dev; producción la lanza Pacc.")
    if RUNS_SQL.search(cmd) and PROD.search(cmd) and WRITE_SQL.search(cmd):
        block("el comando mezcla db_prod con SQL de escritura.")


if __name__ == "__main__":
    main()
