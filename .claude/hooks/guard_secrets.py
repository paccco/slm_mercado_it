#!/usr/bin/env python3
"""PreToolUse: evita que los secretos entren en el contexto de Claude.

Bloquea leer o editar .env (no .env.example), ~/.aws/ y ~/.motherduck, y los comandos Bash que
impriman tokens o variables de entorno. Cargar .env para ejecutar algo (`uv run --env-file .env ...`)
sí está permitido: no imprime nada.
"""

import re

from _common import block, read_event

SECRET_VARS = (
    r"(MOTHERDUCK_TOKEN|motherduck_token|SLM_API_KEY|HF_TOKEN|"
    r"AWS_SECRET_ACCESS_KEY|AWS_ACCESS_KEY_ID|AWS_SESSION_TOKEN)"
)
READERS = (
    r"(cat|less|more|head|tail|bat|batcat|grep|rg|egrep|sed|awk|cut|sort|"
    r"strings|xxd|od|base64|cp|mv|scp|curl|nl|tac|diff)"
)
BASH_PATTERNS = [
    (re.compile(rf"\b{READERS}\b[^|;&\n]*(?<![\w.])\.env(?!\.example|\.sample)\b"), "leer .env"),
    (re.compile(r"\.aws/(credentials|config)"), "leer credenciales de AWS"),
    (re.compile(rf"\$\{{?{SECRET_VARS}\b"), "expandir una variable con secretos"),
    (re.compile(rf"\b(printenv|echo|print)\b[^|;&\n]*\b{SECRET_VARS}\b"), "imprimir un secreto"),
    (
        re.compile(r"(^|[;&|\n]\s*)(printenv|env|export\s+-p|set)\s*($|[|;&>\n])"),
        "volcar todas las variables de entorno",
    ),
    (re.compile(r"motherduck_token="), "poner el token en una cadena de conexión"),
]


def is_secret_path(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    if name == ".env" or (name.startswith(".env.") and name not in (".env.example", ".env.sample")):
        return True
    return bool(re.search(r"(^|/)\.aws(/|$)|(^|/)\.motherduck", path))


def main() -> None:
    event = read_event()
    tool_input = event.get("tool_input") or {}
    if event.get("tool_name") == "Bash":
        for pattern, what in BASH_PATTERNS:
            if pattern.search(tool_input.get("command", "")):
                block(f"el comando intenta {what}.")
        return
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path") or ""
    if is_secret_path(path):
        block(f"'{path}' contiene secretos.")


if __name__ == "__main__":
    main()
