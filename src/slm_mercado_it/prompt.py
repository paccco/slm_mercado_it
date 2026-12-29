"""Monta los mensajes de cada llamada a partir de contract/prompt_v<n>.md, la única copia del prompt."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

# Con 16.000 caracteres se recorta menos del 1 % de las ofertas (ver prompt_v2.md)
MAX_DESCRIPTION_CHARS = 16_000


@dataclass(frozen=True)
class Offer:
    title: str
    regex_technologies: list[str]
    description: str


@dataclass(frozen=True)
class Prompt:
    version: int
    system: str
    examples: list[tuple[str, dict]]  # (mensaje user, respuesta)

    def messages(self, offer: Offer) -> tuple[list[dict], bool]:
        """Mensajes de la llamada y si se ha recortado la description."""
        truncated = len(offer.description) > MAX_DESCRIPTION_CHARS
        messages = [{"role": "system", "content": self.system}]
        for user, answer in self.examples:
            messages.append({"role": "user", "content": user})
            # JSON compacto: el modelo imita el formato y gasta menos tokens de salida
            compact = json.dumps(answer, ensure_ascii=False, separators=(",", ":"))
            messages.append({"role": "assistant", "content": compact})
        messages.append({"role": "user", "content": render_user(offer)})
        return messages, truncated


def render_user(offer: Offer) -> str:
    technologies = json.dumps(offer.regex_technologies, ensure_ascii=False)
    description = offer.description[:MAX_DESCRIPTION_CHARS]
    return (
        f"Title: {offer.title}\nDetected technologies: {technologies}\n\n"
        f'Description:\n"""\n{description}\n"""'
    )


def load_prompt(contract_dir: Path, version: int) -> Prompt:
    text = (contract_dir / f"prompt_v{version}.md").read_text(encoding="utf-8")
    system = re.search(r"^## System\n+```text\n(.*?)\n```$", text, re.M | re.S)
    if system is None:
        raise ValueError(f"prompt_v{version}.md no tiene el bloque System")
    examples = [
        (m[1], json.loads(m[2]))
        for m in re.finditer(
            r"^### Ejemplo \d+.*?^```text\n(.*?)\n```$\n+^```json\n(.*?)\n```$", text, re.M | re.S
        )
    ]
    return Prompt(version, system[1], examples)
