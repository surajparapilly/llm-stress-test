"""T1: multi-step arithmetic word problems with 3 to 6 operations."""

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
OPERATIONS_BY_DIFFICULTY = {1: (3,), 2: (4,), 3: (5, 6)}
LIMIT = 100_000


def _step(kind: str, value: int, unit: str, rng) -> tuple[str, int, dict] | None:
    """Return (sentence, new value, record), or None if this step is not valid here."""
    if kind == "add":
        n = rng.randint(17, 480)
        return f"Then {n} more {unit} arrive.", value + n, {"op": kind, "n": n}
    if kind == "sub":
        if value < 40:
            return None
        n = rng.randint(13, min(value - 1, 480))
        return f"After that, {n} {unit} are sent away.", value - n, {"op": kind, "n": n}
    if kind == "mul":
        n = rng.randint(2, 7)
        text = f"Next, new stock multiplies the number of {unit} by {n}."
        return text, value * n, {"op": kind, "n": n}
    divisors = [d for d in range(2, 10) if value % d == 0 and value // d >= 20]
    if not divisors:
        return None
    n = rng.choice(divisors)
    text = f"The {unit} are then split into {n} equal groups, and only one group is kept."
    return text, value // n, {"op": kind, "n": n}


def generate(seed: int) -> dict:
    rng = rng_for("T1", seed)
    difficulty = difficulty_for(seed)
    n_ops = rng.choice(OPERATIONS_BY_DIFFICULTY[difficulty])
    place, unit = rng.choice(SETTINGS)
    start = rng.randint(120, 960)
    lines = [f"A {place} starts the day with {start} {unit}."]
    value, steps = start, []
    while len(steps) < n_ops:
        # Always include a multiplication or division, so items are not pure addition chains.
        kinds = ("add", "sub", "mul", "div")
        if len(steps) == n_ops - 1 and not any(s["op"] in ("mul", "div") for s in steps):
            kinds = ("mul",)
        result = _step(rng.choice(kinds), value, unit, rng)
        if result is None or result[1] > LIMIT:
            continue
        sentence, value, record = result
        lines.append(sentence)
        steps.append(record)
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
        meta={"start": start, "steps": steps, "n_operations": n_ops},
    )
