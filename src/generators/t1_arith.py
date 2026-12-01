"""T1: multi-step arithmetic word problems.

LEVELS are the settings tried in the difficulty sweep; DIFFICULTY picks the three used for
items.
"""

from generators.base import difficulty_for, make_item, rng_for
from generators.distractors import T1_TEMPLATES, numbered

SETTINGS = (
    ("warehouse", "crates"),
    ("library", "books"),
    ("bakery", "bread rolls"),
    ("nursery", "seedlings"),
    ("print shop", "posters"),
    ("depot", "spare parts"),
    ("museum store", "catalogued objects"),
    ("recycling centre", "glass bottles"),
)
# level -> number of operations, range for additions and subtractions, range for factors
LEVELS = {
    1: {"operations": 6, "terms": (100, 999), "factors": (2, 9)},
    2: {"operations": 9, "terms": (1_000, 9_999), "factors": (12, 29)},
    3: {"operations": 13, "terms": (1_000, 9_999), "factors": (12, 97)},
    4: {"operations": 18, "terms": (10_000, 99_999), "factors": (12, 97)},
    5: {"operations": 26, "terms": (10_000, 99_999), "factors": (103, 997)},
}
DIFFICULTY = {1: 3, 2: 4, 3: 5}  # item difficulty -> level, chosen from the sweep
CEILING = 1_000_000_000
FLOOR = 100


def _step(kind: str, value: int, unit: str, spec: dict, rng) -> tuple[str, int, int]:
    """Return (sentence, new value, operand)."""
    if kind == "add":
        n = rng.randint(*spec["terms"])
        return f"Then {n} more {unit} arrive.", value + n, n
    if kind == "sub":
        n = rng.randint(*spec["terms"])
        return f"After that, {n} {unit} are sent away.", value - n, n
    n = rng.randint(*spec["factors"])
    if kind == "mul":
        return f"Next, new stock multiplies the number of {unit} by {n}.", value * n, n
    text = f"Then the number of {unit} is divided by {n}, and any remainder is dropped."
    return text, value // n, n


def build(seed: int, level: int, difficulty: int) -> dict:
    spec = LEVELS[level]
    rng = rng_for("T1", seed)
    place, unit = rng.choice(SETTINGS)
    n_operations = spec["operations"]
    while True:
        start = rng.randint(*spec["terms"])
        lines = [f"A {place} starts the day with {start} {unit}."]
        value, steps, attempts = start, [], 0
        while len(steps) < n_operations and attempts < 1_000:
            attempts += 1
            kind = rng.choice(("add", "sub", "mul", "div"))
            sentence, result, n = _step(kind, value, unit, spec, rng)
            if not FLOOR <= result <= CEILING:
                continue
            lines.append(sentence)
            steps.append({"op": kind, "n": n})
            value = result
        # At least a third of the steps multiply or divide, with at least one of each.
        kinds = [s["op"] for s in steps]
        heavy = kinds.count("mul") + kinds.count("div")
        if (len(steps) == n_operations and heavy >= n_operations // 3
                and "mul" in kinds and "div" in kinds):
            break
    return make_item(
        task="T1",
        seed=seed,
        difficulty=difficulty,
        lines=lines,
        question=f"How many {unit} does the {place} have at the end?",
        answer_instruction="For your answer, give a single whole number.",
        answer=str(value),
        distractors=numbered(T1_TEMPLATES, 10, rng_for("T1", seed, "distract"), place=place),
        first_slot=1,
        meta={"start": start, "steps": steps, "n_operations": n_operations, "level": level},
    )


def generate(seed: int) -> dict:
    difficulty = difficulty_for(seed)
    return build(seed, DIFFICULTY[difficulty], difficulty)
