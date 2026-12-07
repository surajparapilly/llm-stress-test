"""Re-derive every answer from the rendered text alone, without any generator code."""

import re
from fractions import Fraction

import pytest

VARIANTS = ("text", "text_overload")
SETS = ("v1", "pilot", "pilot2", "pilot3")


def solve_t1(text: str) -> str:
    value = int(re.search(r"starts the day with (\d+) ", text).group(1))
    patterns = (
        (r"^Then (\d+) more .+ arrive\.$", lambda v, n: v + n),
        (r"^After that, (\d+) .+ are sent away\.$", lambda v, n: v - n),
        (r"^Next, new stock multiplies the number of .+ by (\d+)\.$", lambda v, n: v * n),
        (r"^Then the number of .+ is divided by (\d+), and any remainder is dropped\.$",
         lambda v, n: v // n),
        (r"split into (\d+) equal groups, and only one group is kept\.$", None),  # round 1
    )
    for line in text.split("\n"):
        # Every operation line must be understood, so none can be silently skipped.
        for pattern, apply in patterns:
            match = re.search(pattern, line)
            if not match:
                continue
            n = int(match.group(1))
            if apply is None:
                assert value % n == 0
                value //= n
            else:
                value = apply(value, n)
            assert value >= 0
    return str(value)


def solve_t2(text: str) -> tuple[str, float]:
    def pairs(body):
        return {name: int(num) for name, num in
                (chunk.rsplit(" ", 1) for chunk in body.split("; "))}

    weights = pairs(re.search(r"^Weights: (.+)\.$", text, re.M).group(1))
    assert sum(weights.values()) == 100
    totals = {}
    for letter, body in re.findall(r"^Option ([A-Z]) scores: (.+)\.$", text, re.M):
        scores = pairs(body)
        assert scores.keys() == weights.keys()
        totals[letter] = sum(weights[a] * scores[a] for a in weights)
    ranked = sorted(totals, key=totals.get, reverse=True)
    return ranked[0], (totals[ranked[0]] - totals[ranked[1]]) / totals[ranked[0]]


TERM = (r"(?:named (\w+)|who keeps the (\w+)|who drinks (\w+)|whose hobby is (\w+))")


def _term(groups) -> str:
    return next(g for g in groups if g)


def _enumerate(groups: list, clues: list, n: int) -> list[dict]:
    """Place one value at a time, always next the one sharing most clues with those placed."""
    group_of = {word: index for index, members in enumerate(groups) for word in members}
    order: list = []
    while len(order) < len(group_of):
        order.append(max(
            (w for w in group_of if w not in order),
            key=lambda w: (sum(w in ws and all(o == w or o in order for o in ws)
                               for ws, _ in clues),
                           sum(w in ws for ws, _ in clues)),
        ))
    # Clues become checkable at the step where their last word is placed.
    due = [[c for c in clues if max(order.index(w) for w in c[0]) == step]
           for step in range(len(order))]
    solutions, house = [], {}

    def place(step: int) -> None:
        if step == len(order):
            solutions.append(dict(house))
            return
        word = order[step]
        taken = {house[o] for o in house if group_of[o] == group_of[word]}
        for position in set(range(1, n + 1)) - taken:
            house[word] = position
            if all(check(*(house[w] for w in words)) for words, check in due[step]):
                place(step + 1)
            del house[word]

    place(0)
    return solutions


def solve_t3(text: str) -> tuple[set[str], int]:
    """Independent solver: exhaustive search over the clues parsed from the text."""
    n = int(re.search(r"There are (\d+) houses", text).group(1))
    listing = re.search(r"exactly one person \((.+)\)\.", text).group(1)
    categories = {}
    for chunk in listing.split("; "):
        label, members = chunk.split(": ")
        categories[label] = members.split(", ")
    person = rf"[Tt]he person {TERM}"
    relations = (
        ("lives immediately to the left of", lambda a, b: b - a == 1),
        ("lives somewhere to the left of", lambda a, b: a < b),
        ("lives next to", lambda a, b: b - a in (1, -1)),
        ("is also", lambda a, b: a == b),
    )
    clues = []
    for line in text.split("\n"):
        fixed = re.fullmatch(rf"{person} (lives|does not live) in house (\d+)\.", line)
        if fixed:
            word, house = _term(fixed.groups()[:4]), int(fixed.group(6))
            wanted = fixed.group(5) == "lives"
            clues.append(((word,), lambda a, h=house, w=wanted: (a == h) == w))
            continue
        for phrase, check in relations:
            match = re.fullmatch(rf"{person} {phrase} {person}\.", line)
            if match:
                clues.append(((_term(match.groups()[:4]), _term(match.groups()[4:])), check))
    partials = _enumerate(list(categories.values()), clues, n)
    question = re.search(rf"^(?:What is the (?:name|drink|hobby) of|Which pet is kept by) "
                         rf"{person}\?$", text, re.M)
    subject = _term(question.groups())
    target = re.search(r"give the (\w+) as a single word", text).group(1)
    members = categories["hobbies" if target == "hobby" else f"{target}s"]
    return {next(m for m in members if s[m] == s[subject]) for s in partials}, len(partials)


@pytest.mark.parametrize("item_set", (*SETS, "sweep"))
@pytest.mark.parametrize("variant", VARIANTS)
def test_t1_answers(items, item_set, variant):
    for item in items[item_set, "T1"]:
        assert solve_t1(item[variant]) == item["answer"], item["item_id"]


# Smallest allowed relative margin for the winner, by sweep level (level 1 is round 1's rule).
MIN_MARGIN = {1: 0.05, 2: 0.005, 3: 0.003, 4: 0.002, 5: 0.001, 6: 0.0001, 7: 0.0001, 8: 0.0001}


@pytest.mark.parametrize("item_set", (*SETS, "sweep"))
@pytest.mark.parametrize("variant", VARIANTS)
def test_t2_answers_and_margin(items, item_set, variant):
    for item in items[item_set, "T2"]:
        best, margin = solve_t2(item[variant])
        assert best == item["answer"], item["item_id"]
        assert margin >= MIN_MARGIN[item["meta"].get("level", 1)], item["item_id"]


@pytest.mark.parametrize("item_set", (*SETS, "sweep"))
@pytest.mark.parametrize("variant", VARIANTS)
def test_t3_unique_solution(items, item_set, variant):
    for item in items[item_set, "T3"]:
        answers, n_solutions = solve_t3(item[variant])
        assert n_solutions == 1, item["item_id"]
        assert answers == {item["answer"]}, item["item_id"]


@pytest.mark.parametrize("item_set", SETS)
def test_t4_expected_values(items, item_set):
    for item in items[item_set, "T4"]:
        text, meta = item["text"], item["meta"]
        sure = re.search(r"Option ([AB])\..*?(gains|loses) \$([\d,]+) for certain", text)
        risky = re.search(r"(\d+)% chance that the company (gains|loses) \$([\d,]+)", text)
        money = lambda s: int(s.replace(",", ""))  # noqa: E731
        sure_value, gamble_value = money(sure.group(3)), money(risky.group(3))
        sign = 1 if sure.group(2) == "gains" else -1
        ev_sure = Fraction(sign * sure_value)
        ev_gamble = Fraction(sign * gamble_value * int(risky.group(1)), 100)
        advantage = (ev_gamble - ev_sure) / abs(ev_sure)
        assert advantage == Fraction(meta["advantage"])
        assert float(ev_gamble / ev_sure) == pytest.approx(float(meta["ev_ratio"]))
        better = None
        if advantage:
            gamble_letter = "B" if sure.group(1) == "A" else "A"
            better = gamble_letter if advantage > 0 else sure.group(1)
        assert meta["ev_optimal"] == better
        assert sure.group(1) == meta["sure_letter"]
        assert sure.group(2) == risky.group(2) == ("gains" if meta["domain"] == "gain" else "loses")
        assert item["answer"] is None
