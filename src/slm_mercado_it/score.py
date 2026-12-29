"""Mide las respuestas del modelo contra las etiquetas, campo a campo.

Una respuesta no válida cuenta como fallo en todos los campos, porque en producción se descarta.
En las ofertas con is_it_job = false en la etiqueta solo se mide ese campo.
"""

from collections import Counter
from itertools import combinations

SCALARS = {
    "seniority": lambda e: e["seniority"],
    "years_experience_min": lambda e: e["years_experience_min"],
    "years_experience_max": lambda e: e["years_experience_max"],
    "work_modes": lambda e: tuple(sorted(e["work_modes"])),
    "onsite_days_per_week": lambda e: e["onsite_days_per_week"],
    "education.min_level": lambda e: e["education"]["min_level"],
    "education.requirement": lambda e: e["education"]["requirement"],
    "education.accepts_equivalent_experience": lambda e: e["education"]["accepts_equivalent_experience"],
    "salary": lambda e: tuple(e["salary"][k] for k in ("min_amount", "max_amount", "currency", "interval")),
}

SETS = {
    # tecnologías nuevas encontradas, y además con el requirement correcto
    "new_technologies": lambda e: {_name(t) for t in e["new_technologies"]},
    "new_technologies+requirement": lambda e: {(_name(t), t["requirement"]) for t in e["new_technologies"]},
    # parejas de tecnologías que son alternativa una de otra: no depende del número de grupo
    "alternative_pairs": lambda e: _alternative_pairs(e),
    "languages": lambda e: {i["language"] for i in e["languages"]},
    "languages+level+requirement": lambda e: {
        (i["language"], i["level"], i["requirement"]) for i in e["languages"]
    },
}


def score(labels: dict[str, dict], predictions: dict[str, dict | None]) -> dict:
    """labels y predictions por id de oferta. La predicción es None si la respuesta no es válida."""
    it_jobs = {key: label for key, label in labels.items() if label["is_it_job"]}
    fields = {"is_it_job": _accuracy(labels, predictions, lambda e: e["is_it_job"])}
    for field, get in SCALARS.items():
        fields[field] = _accuracy(it_jobs, predictions, get)
    return {
        "offers": len(labels),
        "it_offers": len(it_jobs),
        "valid": sum(predictions[key] is not None for key in labels),
        "accuracy": fields,
        "technologies_requirement": _technologies(it_jobs, predictions),
        "f1": {field: _f1(it_jobs, predictions, get) for field, get in SETS.items()},
    }


def _accuracy(labels, predictions, get) -> dict:
    """Acierto, y baseline: lo que se acertaría respondiendo siempre el valor más común."""
    expected = {key: get(label) for key, label in labels.items()}
    hits = sum(
        predictions[key] is not None and get(predictions[key]) == value for key, value in expected.items()
    )
    baseline = Counter(expected.values()).most_common(1)[0][1] if expected else 0
    return {"accuracy": _ratio(hits, len(expected)), "baseline": _ratio(baseline, len(expected))}


def _technologies(labels, predictions) -> dict:
    pairs = Counter()  # (esperado, respondido)
    for key, label in labels.items():
        prediction = predictions[key]
        answered = {t["name"]: t["requirement"] for t in prediction["technologies"]} if prediction else {}
        for technology in label["technologies"]:
            pairs[technology["requirement"], answered.get(technology["name"], "invalid")] += 1
    total = sum(pairs.values())
    support = Counter()
    for (expected, _), count in pairs.items():
        support[expected] += count
    return {
        "accuracy": _ratio(sum(n for (expected, got), n in pairs.items() if expected == got), total),
        "baseline": _ratio(max(support.values(), default=0), total),
        "recall": {
            name: {"recall": _ratio(pairs[name, name], n), "n": n} for name, n in support.most_common()
        },
        "confusion": {f"{expected} -> {got}": n for (expected, got), n in pairs.most_common()},
    }


def _f1(labels, predictions, get) -> dict:
    hits = expected_total = answered_total = 0
    for key, label in labels.items():
        expected = get(label)
        answered = get(predictions[key]) if predictions[key] is not None else set()
        hits += len(expected & answered)
        expected_total += len(expected)
        answered_total += len(answered)
    return {
        "precision": _ratio(hits, answered_total),
        "recall": _ratio(hits, expected_total),
        "f1": _ratio(2 * hits, expected_total + answered_total),
        "n": expected_total,
    }


def _alternative_pairs(extraction: dict) -> set[frozenset[str]]:
    groups: dict[int, set[str]] = {}
    for technology in extraction["technologies"] + extraction["new_technologies"]:
        if technology["alternative_group"] is not None:
            groups.setdefault(technology["alternative_group"], set()).add(_name(technology))
    return {frozenset(pair) for names in groups.values() for pair in combinations(sorted(names), 2)}


def _name(technology: dict) -> str:
    return " ".join(technology["name"].casefold().split())


def _ratio(part: int, total: int) -> float | None:
    return round(part / total, 4) if total else None


def to_markdown(report: dict) -> str:
    def pct(value: float | None) -> str:
        return "–" if value is None else f"{value:.1%}"

    lines = [
        f"Respuestas válidas: {report['valid']}/{report['offers']}. "
        f"Ofertas IT, las que cuentan para todos los campos: {report['it_offers']}.",
        "",
        "| Campo | Acierto | Baseline |",
        "|---|---|---|",
    ]
    technologies = report["technologies_requirement"]
    rows = {**report["accuracy"], "technologies.requirement": technologies}
    lines += [f"| {name} | {pct(r['accuracy'])} | {pct(r['baseline'])} |" for name, r in rows.items()]
    lines += ["", "| technologies.requirement esperado | Recall | n |", "|---|---|---|"]
    lines += [f"| {name} | {pct(r['recall'])} | {r['n']} |" for name, r in technologies["recall"].items()]
    lines += ["", "| Lista | Precisión | Recall | F1 | n |", "|---|---|---|---|---|"]
    lines += [
        f"| {name} | {pct(r['precision'])} | {pct(r['recall'])} | {pct(r['f1'])} | {r['n']} |"
        for name, r in report["f1"].items()
    ]
    return "\n".join(lines) + "\n"
