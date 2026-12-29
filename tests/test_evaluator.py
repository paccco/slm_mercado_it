import copy
import json
from pathlib import Path

import pytest

from slm_mercado_it.contract import load_schema, schema_for, validate
from slm_mercado_it.evaluate import check
from slm_mercado_it.prompt import MAX_DESCRIPTION_CHARS, Offer, load_prompt, render_user
from slm_mercado_it.sample import load_labels, load_offers
from slm_mercado_it.score import score

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = load_schema(ROOT / "contract", 2)
PROMPT = load_prompt(ROOT / "contract", 2)
OFFERS = load_offers(ROOT / "eval" / "sample_v1")
LABELS = load_labels(ROOT / "eval" / "sample_v1")


def test_sample_is_complete():
    assert len(OFFERS) == 100
    assert OFFERS.keys() == LABELS.keys()


def test_labels_follow_the_contract():
    errors = {k: validate(SCHEMA, LABELS[k], OFFERS[k].regex_technologies) for k in LABELS}
    assert {k: e for k, e in errors.items() if e} == {}


def test_offers_render_as_in_the_sample():
    for key, offer in OFFERS.items():
        text = (ROOT / "eval" / "sample_v1" / "offers" / f"{key}.md").read_text(encoding="utf-8")
        assert text.rstrip().endswith(render_user(offer)), key


def test_prompt_messages():
    messages, truncated = PROMPT.messages(OFFERS["001"])
    assert [m["role"] for m in messages] == ["system"] + ["user", "assistant"] * 4 + ["user"]
    assert not truncated
    for user, answer in PROMPT.examples:
        names = json.loads(user.split("Detected technologies: ")[1].split("\n")[0])
        assert validate(SCHEMA, answer, names) == []


def test_long_description_is_truncated():
    messages, truncated = PROMPT.messages(Offer("t", [], "x" * (MAX_DESCRIPTION_CHARS + 1)))
    assert truncated
    assert messages[-1]["content"].count("x") == MAX_DESCRIPTION_CHARS


def test_schema_for_offer():
    technologies = schema_for(SCHEMA, ["Java", "SQL"])["properties"]["technologies"]
    assert technologies["items"]["properties"]["name"] == {"enum": ["Java", "SQL"]}
    assert technologies["minItems"] == technologies["maxItems"] == 2
    empty = schema_for(SCHEMA, [])["properties"]["technologies"]
    assert empty["maxItems"] == 0
    assert "enum" not in empty["items"]["properties"]["name"]
    assert "maxItems" not in SCHEMA["properties"]["technologies"]  # no toca el original


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda e: e["technologies"].pop(), "technologies: no hay"),
        (lambda e: e["new_technologies"][0].update(name="java"), "repite"),
        (lambda e: e["technologies"][0].update(alternative_group=1), "un solo miembro"),
        (lambda e: e["technologies"][0].update(alternative_group=2), "seguidos"),
        (lambda e: e.update(onsite_days_per_week=3), "onsite_days"),
        (lambda e: e.update(years_experience_max=1), "years_experience"),
        (lambda e: e["education"].update(min_level="bachelor"), "education"),
        (lambda e: e["salary"].update(min_amount=30000), "salary"),
        (lambda e: e.pop("seniority"), "schema"),
    ],
)
def test_contract_rules(change, message):
    extraction = copy.deepcopy(LABELS["001"])
    change(extraction)
    assert any(message in error for error in validate(SCHEMA, extraction, OFFERS["001"].regex_technologies))


def test_perfect_answers_score_one():
    result = score(LABELS, LABELS)
    assert result["valid"] == 100
    assert result["it_offers"] == 88
    assert {r["accuracy"] for r in result["accuracy"].values()} == {1.0}
    assert result["technologies_requirement"]["accuracy"] == 1.0
    assert {r["f1"] for r in result["f1"].values()} == {1.0}


def test_invalid_answers_count_as_failures():
    result = score(LABELS, dict.fromkeys(LABELS))
    assert result["valid"] == 0
    assert {r["accuracy"] for r in result["accuracy"].values()} == {0.0}
    assert result["technologies_requirement"]["accuracy"] == 0.0
    assert {r["f1"] for r in result["f1"].values()} == {0.0}


def test_non_it_offers_only_count_for_is_it_job():
    key = next(k for k, label in LABELS.items() if not label["is_it_job"])
    predictions = dict(LABELS)
    predictions[key] = {**LABELS[key], "seniority": "intern", "years_experience_min": 39}
    assert score(LABELS, predictions) == score(LABELS, LABELS)


def test_group_numbers_do_not_matter():
    label = copy.deepcopy(LABELS["001"])
    for technology in label["technologies"][:2]:
        technology["alternative_group"] = 1
    for technology in label["technologies"][2:4]:
        technology["alternative_group"] = 2
    swapped = copy.deepcopy(label)
    for technology in swapped["technologies"][:4]:
        technology["alternative_group"] = 3 - technology["alternative_group"]
    assert score({"a": label}, {"a": swapped})["f1"]["alternative_pairs"]["f1"] == 1.0


def test_check_cut_and_broken_answers():
    row = {"call_error": None, "finish_reason": "length", "content": "{"}
    assert check(row, SCHEMA, []) == (None, ["respuesta cortada por max_tokens"])
    extraction, errors = check({**row, "finish_reason": "stop"}, SCHEMA, [])
    assert extraction is None
    assert errors[0].startswith("JSON")


def test_check_keeps_answers_that_only_break_rules():
    broken = {**LABELS["001"], "onsite_days_per_week": 3}
    row = {"call_error": None, "finish_reason": "stop", "content": json.dumps(broken)}
    extraction, errors = check(row, SCHEMA, OFFERS["001"].regex_technologies)
    assert extraction == broken
    assert errors
    row["content"] = "{}"
    assert check(row, SCHEMA, [])[0] is None
