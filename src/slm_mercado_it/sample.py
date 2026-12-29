"""Lee la muestra etiquetada (eval/sample_v<n>)."""

import json
import re
from pathlib import Path

from .prompt import Offer

OFFER = re.compile(
    r"^Title: (?P<title>.*)\nDetected technologies: (?P<technologies>\[.*\])\n\n"
    r'Description:\n"""\n(?P<description>.*)\n"""\s*\Z',
    re.M | re.S,
)


def load_offers(sample_dir: Path) -> dict[str, Offer]:
    return {path.stem: parse_offer(path) for path in sorted((sample_dir / "offers").glob("*.md"))}


def parse_offer(path: Path) -> Offer:
    header, separator, body = path.read_text(encoding="utf-8").partition("\nTitle: ")
    match = OFFER.match("Title: " + body) if separator else None
    if match is None:
        raise ValueError(f"{path}: formato de oferta no reconocido")
    return Offer(match["title"], json.loads(match["technologies"]), match["description"])


def load_labels(sample_dir: Path) -> dict[str, dict]:
    return {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((sample_dir / "labels").glob("*.json"))
    }
