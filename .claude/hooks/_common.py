"""Utilidades compartidas por los hooks de Claude Code (solo stdlib)."""

import json
import sys


def read_event() -> dict:
    """Lee el JSON que Claude Code pasa por stdin. Si falla, no bloquea."""
    try:
        return json.load(sys.stdin)
    except ValueError:
        sys.exit(0)


def block(reason: str) -> None:
    """Exit 2 = bloquear la herramienta; stderr se le muestra a Claude."""
    print(f"BLOQUEADO por hook: {reason}", file=sys.stderr)
    sys.exit(2)
