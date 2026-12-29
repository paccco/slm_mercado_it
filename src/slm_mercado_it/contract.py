"""Schema por oferta y validación de la respuesta con las reglas de contract/contract.md."""

import copy
import json
from collections import defaultdict
from pathlib import Path

from jsonschema import Draft202012Validator


def load_schema(contract_dir: Path, version: int) -> dict:
    return json.loads((contract_dir / f"extraction_schema_v{version}.json").read_text(encoding="utf-8"))


def schema_for(schema: dict, regex_technologies: list[str]) -> dict:
    """Schema que se manda al servidor: technologies limitada a la lista de la regex de la oferta."""
    result = copy.deepcopy(schema)
    technologies = result["properties"]["technologies"]
    technologies["minItems"] = technologies["maxItems"] = len(regex_technologies)
    if regex_technologies:  # un enum vacío no es válido
        technologies["items"]["properties"]["name"] = {"enum": list(regex_technologies)}
    # Los generadores de gramáticas no siempre lo admiten; lo comprueba validate()
    result["properties"]["work_modes"].pop("uniqueItems", None)
    return result


def validate(schema: dict, extraction: object, regex_technologies: list[str]) -> list[str]:
    """Errores de la respuesta. Lista vacía si es válida."""
    errors = [
        f"schema: {error.json_path}: {error.message}"
        for error in Draft202012Validator(schema).iter_errors(extraction)
    ]
    if errors:
        return errors  # las reglas dan por hecho que la forma es correcta

    technologies, new = extraction["technologies"], extraction["new_technologies"]
    if sorted(t["name"] for t in technologies) != sorted(regex_technologies):
        errors.append("technologies: no hay exactamente una entrada por tecnología de la regex")
    if {t["name"].casefold() for t in new} & {name.casefold() for name in regex_technologies}:
        errors.append("new_technologies: repite una tecnología de la regex")

    groups = defaultdict(list)
    for technology in technologies + new:
        if technology["alternative_group"] is not None:
            groups[technology["alternative_group"]].append(technology["requirement"])
    if sorted(groups) != list(range(1, len(groups) + 1)):
        errors.append("alternative_group: los números no van seguidos desde 1")
    for number, requirements in sorted(groups.items()):
        if len(requirements) < 2:
            errors.append(f"alternative_group {number}: un solo miembro")
        if len(set(requirements)) > 1:
            errors.append(f"alternative_group {number}: requirement distintos")
        if "not_a_technology" in requirements:
            errors.append(f"alternative_group {number}: incluye not_a_technology")

    days, modes = extraction["onsite_days_per_week"], extraction["work_modes"]
    if modes == ["onsite"]:
        if days != 5:
            errors.append("onsite_days_per_week: debe ser 5 si solo es presencial")
    elif days is not None and "hybrid" not in modes:
        errors.append("onsite_days_per_week: solo puede tener valor si hay híbrido")

    if _inverted(extraction["years_experience_min"], extraction["years_experience_max"]):
        errors.append("years_experience: mínimo mayor que máximo")

    education = extraction["education"]
    if (education["min_level"] in ("none", "unknown")) != (education["requirement"] is None):
        errors.append("education: requirement no cuadra con min_level")

    salary = extraction["salary"]
    if _inverted(salary["min_amount"], salary["max_amount"]):
        errors.append("salary: mínimo mayor que máximo")
    has_amount = salary["min_amount"] is not None or salary["max_amount"] is not None
    for field in ("currency", "interval"):
        if has_amount != (salary[field] is not None):
            errors.append(f"salary: {field} no cuadra con los importes")
    return errors


def _inverted(low: float | None, high: float | None) -> bool:
    return low is not None and high is not None and low > high
