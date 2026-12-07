"""T3: zebra-style grid puzzles with a unique, solver-verified solution."""

from generators.base import difficulty_for, make_item, rng_for
from generators.distractors import T3_STATEMENTS, plain

CATEGORIES = {
    "name": ("Maya", "Omar", "Priya", "Lucas", "Hana", "Diego"),
    "pet": ("cat", "dog", "parrot", "rabbit", "turtle", "hamster"),
    "drink": ("tea", "coffee", "juice", "milk", "cocoa", "lemonade"),
    "hobby": ("chess", "painting", "cycling", "gardening", "baking", "singing"),
}
PHRASES = {
    "name": "the person named {}",
    "pet": "the person who keeps the {}",
    "drink": "the person who drinks {}",
    "hobby": "the person whose hobby is {}",
}
CLUE_WEIGHTS = {"same": 5, "left_immediate": 4, "next_to": 3, "left_of": 3, "not_at": 2, "at": 1}
# Fewer direct clues, so more chains of position reasoning are needed.
RELATIONAL_WEIGHTS = {"same": 2, "left_immediate": 4, "next_to": 4, "left_of": 4, "not_at": 2,
                      "at": 1}
# level -> (number of houses, number of categories, clue weights). Levels 1-3 are the original
# shapes; 4-6 were added for the round 3 difficulty sweep.
LEVELS = {
    1: (3, 3, CLUE_WEIGHTS),
    2: (4, 3, CLUE_WEIGHTS),
    3: (5, 4, CLUE_WEIGHTS),
    4: (5, 4, RELATIONAL_WEIGHTS),
    5: (6, 4, CLUE_WEIGHTS),
    6: (6, 4, RELATIONAL_WEIGHTS),
}
DIFFICULTY = {1: 3, 2: 5, 3: 6}  # item difficulty -> level, chosen from the round 3 sweep
SWEEP_LEVELS = (3, 4, 5, 6)  # levels 1 and 2 were at ceiling in pilot round 2


def holds(kind: str, a: int, b: int) -> bool:
    """Check a clue given the house of its first term and its second term (or house number)."""
    if kind in ("same", "at"):
        return a == b
    if kind == "not_at":
        return a != b
    if kind == "left_immediate":
        return a + 1 == b
    if kind == "left_of":
        return a < b
    return abs(a - b) == 1


def count_solutions(values: dict, n_houses: int, clues: list, limit: int = 2) -> int:
    """Backtracking search with forward checking; stops once ``limit`` solutions are found."""
    variables = [(cat, v) for cat, members in values.items() for v in members]
    domains = {var: set(range(1, n_houses + 1)) for var in variables}
    binary = []
    for kind, first, second in clues:
        if kind in ("at", "not_at"):
            domains[first] = {p for p in domains[first] if holds(kind, p, second)}
        else:
            binary.append((kind, first, second))
    links: dict = {var: [] for var in variables}
    for kind, first, second in binary:
        links[first].append((second, lambda p, q, k=kind: holds(k, p, q)))
        links[second].append((first, lambda p, q, k=kind: holds(k, q, p)))
    for cat, members in values.items():
        for v in members:
            links[(cat, v)] += [((cat, o), lambda p, q: p != q) for o in members if o != v]

    def search(current: dict, assigned: set) -> int:
        if len(assigned) == len(variables):
            return 1
        var = min((v for v in variables if v not in assigned), key=lambda v: len(current[v]))
        found = 0
        for position in sorted(current[var]):
            narrowed = dict(current)
            narrowed[var] = {position}
            for other, ok in links[var]:
                narrowed[other] = {q for q in narrowed[other] if ok(position, q)}
                if not narrowed[other]:
                    break
            else:
                found += search(narrowed, assigned | {var})
            if found >= limit:
                break
        return found

    if any(not d for d in domains.values()):
        return 0
    return search(domains, set())


def _true_clues(solution: dict, n_houses: int) -> dict[str, list]:
    pool: dict = {kind: [] for kind in CLUE_WEIGHTS}
    variables = list(solution)
    for first in variables:
        a = solution[first]
        pool["at"].append(("at", first, a))
        pool["not_at"] += [("not_at", first, p) for p in range(1, n_houses + 1) if p != a]
        for second in variables:
            if first[0] == second[0]:
                continue
            b = solution[second]
            for kind in ("same", "left_immediate", "left_of", "next_to"):
                # "same" and "next_to" are symmetric; keep one ordering of each pair.
                if kind in ("same", "next_to") and first > second:
                    continue
                if holds(kind, a, b):
                    pool[kind].append((kind, first, second))
    return pool


def _phrase(var: tuple) -> str:
    return PHRASES[var[0]].format(var[1])


def _capitalise(text: str) -> str:
    return text[0].upper() + text[1:]


def render_clue(clue: tuple) -> str:
    kind, first, second = clue
    a = _capitalise(_phrase(first))
    if kind == "at":
        return f"{a} lives in house {second}."
    if kind == "not_at":
        return f"{a} does not live in house {second}."
    b = _phrase(second)
    if kind == "same":
        return f"{a} is also {b}."
    if kind == "left_immediate":
        return f"{a} lives immediately to the left of {b}."
    if kind == "left_of":
        return f"{a} lives somewhere to the left of {b}."
    return f"{a} lives next to {b}."


def generate(seed: int) -> dict:
    difficulty = difficulty_for(seed)
    return build(seed, DIFFICULTY[difficulty], difficulty)


def build(seed: int, level: int, difficulty: int) -> dict:
    rng = rng_for("T3", seed)
    n_houses, n_categories, weights = LEVELS[level]
    categories = ["name", *rng.sample(["pet", "drink", "hobby"], n_categories - 1)]
    values = {c: rng.sample(CATEGORIES[c], n_houses) for c in categories}
    solution = {}
    for category, members in values.items():
        for position, value in zip(rng.sample(range(1, n_houses + 1), n_houses), members,
                                   strict=True):
            solution[(category, value)] = position
    pool = _true_clues(solution, n_houses)
    clues: list = []
    while count_solutions(values, n_houses, clues) != 1:
        kinds = [k for k in weights if pool[k]]
        kind = rng.choices(kinds, weights=[weights[k] for k in kinds])[0]
        clues.append(pool[kind].pop(rng.randrange(len(pool[kind]))))
    for clue in rng.sample(clues, len(clues)):  # drop redundant clues
        trimmed = [c for c in clues if c != clue]
        if count_solutions(values, n_houses, trimmed) == 1:
            clues = trimmed
    rng.shuffle(clues)

    # Ask about a pair that no single "same" clue states directly.
    stated = {frozenset((a, b)) for kind, a, b in clues if kind == "same"}
    pairs = [(a, b) for a in solution for b in solution
             if a[0] != b[0] and frozenset((a, b)) not in stated]
    subject, target = rng.choice(pairs)
    target_category = target[0]
    answer = next(v for (c, v), p in solution.items()
                  if c == target_category and p == solution[subject])
    asked = {"name": "What is the name of", "pet": "Which pet is kept by",
             "drink": "What is the drink of", "hobby": "What is the hobby of"}
    listing = "; ".join(f"{c}s: {', '.join(sorted(values[c]))}" for c in categories)
    listing = listing.replace("hobbys", "hobbies")
    lines = [
        f"There are {n_houses} houses in a row, numbered 1 to {n_houses} from left to right. "
        "One person lives in each house.",
        f"Each of the following belongs to exactly one person ({listing}).",
        *[render_clue(c) for c in clues],
    ]
    return make_item(
        task="T3",
        seed=seed,
        difficulty=difficulty,
        lines=lines,
        question=f"{asked[target_category]} {_phrase(subject)}?",
        answer_instruction=f"For your answer, give the {target_category} as a single word.",
        answer=answer,
        distractors=plain(T3_STATEMENTS, 10, rng_for("T3", seed, "distract")),
        first_slot=2,
        meta={"n_houses": n_houses, "values": values, "target_category": target_category,
              "subject": list(subject),
              "clues": [[k, list(a), b if isinstance(b, int) else list(b)] for k, a, b in clues]},
    )
