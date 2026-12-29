"""Pasa la muestra etiquetada por un modelo y mide el resultado campo a campo.

slm-eval --base-url http://localhost:8080/v1 --model <nombre>
slm-eval --rescore runs/<ejecución>      # vuelve a medir sin llamar al modelo
"""

import argparse
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx

from .client import ChatClient
from .contract import load_schema, schema_for, validate
from .prompt import load_prompt
from .sample import load_labels, load_offers
from .score import score, to_markdown

ROOT = Path(__file__).resolve().parents[2]


def extract(client, prompt, schema, key, offer) -> dict:
    """Llama al modelo con una oferta. Un fallo de la llamada queda anotado y no para la evaluación."""
    messages, truncated = prompt.messages(offer)
    started = time.monotonic()
    row = {"id": key, "input_truncated": truncated, "content": None, "call_error": None}
    try:
        completion = client.complete(messages, schema_for(schema, offer.regex_technologies))
    except httpx.HTTPError as exc:
        row["call_error"] = f"{type(exc).__name__}: {exc}"
    else:
        row |= vars(completion)
    row["seconds"] = round(time.monotonic() - started, 2)
    return row


def check(row: dict, schema: dict, regex_technologies: list[str]) -> tuple[dict | None, list[str]]:
    """Respuesta parseada (None si no cumple el schema) y sus errores, incluidos los de las reglas."""
    if row["call_error"]:
        return None, [f"llamada: {row['call_error']}"]
    if row["finish_reason"] == "length":
        return None, ["respuesta cortada por max_tokens"]
    try:
        extraction = json.loads(row["content"])
    except json.JSONDecodeError as exc:
        return None, [f"JSON: {exc}"]
    errors = validate(schema, extraction, regex_technologies)
    return (None if any(e.startswith("schema: ") for e in errors) else extraction), errors


def report(run_dir: Path, sample_dir: Path, contract_dir: Path) -> dict:
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    schema = load_schema(contract_dir, run["schema_version"])
    offers, labels = load_offers(sample_dir), load_labels(sample_dir)
    rows = [
        json.loads(line) for line in (run_dir / "responses.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    answers, errors = {}, {}
    for row in rows:
        answers[row["id"]], found = check(row, schema, offers[row["id"]].regex_technologies)
        if found:
            errors[row["id"]] = found
    answered = {key: labels[key] for key in answers}
    valid = {key: None if key in errors else answer for key, answer in answers.items()}
    result = {
        "run": run,
        "score": score(answered, valid),
        "score_ignoring_rules": score(answered, answers),
        "input_tokens": sum(row.get("input_tokens", 0) for row in rows),
        "output_tokens": sum(row.get("output_tokens", 0) for row in rows),
        "errors": errors,
    }
    (run_dir / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    title = f"# {run['model']} · prompt v{run['prompt_version']}\n\n"
    failures = "".join(f"- {key}: {'; '.join(found)}\n" for key, found in errors.items())
    text = (
        f"{title}{to_markdown(result['score'])}\n"
        "## Sin aplicar las reglas del contrato\n\n"
        "Mide también las respuestas que cumplen el schema pero no las reglas. Sirve para ver qué falla el "
        "modelo;\nen producción esas respuestas se descartan.\n\n"
        f"{to_markdown(result['score_ignoring_rules'])}"
    )
    if failures:
        text += f"\n## Respuestas no válidas\n\n{failures}"
    (run_dir / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Evalúa un modelo con la muestra etiquetada")
    parser.add_argument("--base-url", default=os.environ.get("SLM_BASE_URL", "http://localhost:8080/v1"))
    parser.add_argument("--model", default=os.environ.get("SLM_MODEL"), help="modelo y cuantización")
    parser.add_argument("--prompt-version", type=int, default=2)
    parser.add_argument("--schema-version", type=int, default=2)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--limit", type=int, help="solo las primeras N ofertas")
    parser.add_argument("--sample", type=Path, default=ROOT / "eval" / "sample_v1")
    parser.add_argument("--contract", type=Path, default=ROOT / "contract")
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--rescore", type=Path, metavar="RUN", help="mide otra vez una ejecución guardada")
    args = parser.parse_args()

    if args.rescore:
        report(args.rescore, args.sample, args.contract)
        return
    if not args.model:
        parser.error("falta --model (o SLM_MODEL)")

    prompt = load_prompt(args.contract, args.prompt_version)
    schema = load_schema(args.contract, args.schema_version)
    offers = dict(list(load_offers(args.sample).items())[: args.limit])
    client = ChatClient(args.base_url, args.model, os.environ.get("SLM_API_KEY"))

    now = datetime.now(UTC)
    slug = re.sub(r"[^\w.-]+", "-", args.model)
    run_dir = args.runs / f"{now:%Y%m%dT%H%M%S}_{slug}_p{args.prompt_version}"
    run_dir.mkdir(parents=True)
    run = {
        "model": args.model,
        "prompt_version": args.prompt_version,
        "schema_version": args.schema_version,
        "sample": args.sample.name,
        "started_at": now.isoformat(),
    }
    (run_dir / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")

    with (
        ThreadPoolExecutor(args.concurrency) as pool,
        (run_dir / "responses.jsonl").open("w", encoding="utf-8") as output,
    ):
        rows = pool.map(lambda item: extract(client, prompt, schema, *item), offers.items())
        for done, row in enumerate(rows, 1):
            output.write(json.dumps(row, ensure_ascii=False) + "\n")
            output.flush()
            print(f"{done}/{len(offers)} {row['id']} {row['seconds']} s", flush=True)
    report(run_dir, args.sample, args.contract)
    print(f"Guardado en {run_dir}")


if __name__ == "__main__":
    main()
