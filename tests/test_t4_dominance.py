"""No T4 item may have an obviously better option. Amounts are read from the rendered text."""

import re
from fractions import Fraction

import pytest

from generators.t4_risk import generate

MAX_PERCENT = 60
MIN_AMOUNT_RATIO = Fraction(5, 4)  # gamble amount at least 25% larger than the sure amount
SCENARIO_MARKERS = {"standard": "Follow the established plan:", "act_vs_info": "Act now:"}


def read_choice(text: str) -> dict:
    sure = re.findall(r"company (gains|loses) \$([\d,]+) for certain", text)
    risky = re.findall(r"(\d+)% chance that the company (gains|loses) \$([\d,]+)", text)
    assert len(sure) == 1 and len(risky) == 1, text
    kinds = [k for k, marker in SCENARIO_MARKERS.items() if marker in text]
    assert len(kinds) == 1, text
    money = lambda value: int(value.replace(",", ""))  # noqa: E731
    return {"scenario_type": kinds[0], "percent": int(risky[0][0]),
            "verbs": (sure[0][0], risky[0][1]),
            "sure": money(sure[0][1]), "gamble": money(risky[0][2])}


def assert_not_dominated(item: dict, variant: str) -> str:
    choice = read_choice(item[variant])
    assert choice["verbs"][0] == choice["verbs"][1], item["item_id"]
    assert 0 < choice["percent"] <= MAX_PERCENT, (item["item_id"], choice)
    # With 0 < sure < gamble, each option is strictly better in one of the two outcomes.
    assert choice["sure"] > 0
    assert Fraction(choice["gamble"], choice["sure"]) >= MIN_AMOUNT_RATIO, (item["item_id"], choice)
    return choice["scenario_type"]


@pytest.mark.parametrize("item_set", ("v1", "pilot"))
@pytest.mark.parametrize("variant", ("text", "text_overload"))
def test_no_frozen_t4_item_is_dominated(items, item_set, variant):
    seen = [assert_not_dominated(item, variant) for item in items[item_set, "T4"]]
    assert len(seen) == len(items[item_set, "T4"])
    assert set(seen) == set(SCENARIO_MARKERS), "both scenario types must be checked"


def test_generator_cannot_produce_a_dominated_item():
    seen = {assert_not_dominated(generate(seed), "text") for seed in range(2000)}
    assert seen == set(SCENARIO_MARKERS)
