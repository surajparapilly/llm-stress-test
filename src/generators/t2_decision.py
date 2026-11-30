"""T2: pick the option with the highest weighted score."""

from generators.base import difficulty_for, make_item, rng_for
from generators.distractors import T2_TEMPLATES, numbered

CONTEXTS = {
    "supplier": ("price value", "reliability", "delivery speed", "quality", "support",
                 "flexibility", "sustainability", "documentation"),
    "delivery route": ("fuel economy", "punctuality", "road condition", "capacity", "safety record",
                       "simplicity", "flexibility", "emissions rating"),
    "job candidate": ("experience", "technical skill", "communication", "teamwork", "references",
                      "availability", "leadership", "adaptability"),
    "office location": ("rent value", "transport links", "floor space", "natural light",
                        "amenities", "parking", "internet quality", "room layout"),
}
# difficulty -> (number of options, number of attributes)
SHAPES = {1: (4, 4), 2: (5, 6), 3: (6, 8)}
LETTERS = "ABCDEF"
MIN_MARGIN = 0.05


def _weights(count: int, rng) -> list[int]:
    """Weights in steps of 5 that sum to 100, each at least 5."""
    cuts = sorted(rng.sample(range(1, 20), count - 1))
    return [5 * (b - a) for a, b in zip([0, *cuts], [*cuts, 20], strict=True)]


def generate(seed: int) -> dict:
    rng = rng_for("T2", seed)
    difficulty = difficulty_for(seed)
    n_options, n_attributes = SHAPES[difficulty]
    context = rng.choice(sorted(CONTEXTS))
    attributes = rng.sample(CONTEXTS[context], n_attributes)
    weights = _weights(n_attributes, rng)
    while True:
        scores = [[rng.randint(2, 10) for _ in attributes] for _ in range(n_options)]
        totals = [sum(w * s for w, s in zip(weights, row, strict=True)) for row in scores]
        best, second = sorted(totals, reverse=True)[:2]
        if (best - second) / best >= MIN_MARGIN:
            break
    options = LETTERS[:n_options]
    lines = [
        f"You are choosing one {context} from {n_options} options. Each option is scored from "
        "1 to 10 on several attributes, and higher scores are always better.",
        "An option's weighted total is the sum of each score multiplied by that attribute's "
        "weight. Only the listed attributes and weights count.",
        "Weights: " + "; ".join(f"{a} {w}" for a, w in zip(attributes, weights, strict=True)) + ".",
    ]
    for letter, row in zip(options, scores, strict=True):
        cells = "; ".join(f"{a} {s}" for a, s in zip(attributes, row, strict=True))
        lines.append(f"Option {letter} scores: {cells}.")
    return make_item(
        task="T2",
        seed=seed,
        difficulty=difficulty,
        lines=lines,
        question="Which option has the highest weighted total?",
        answer_instruction="For your answer, give the option letter only.",
        answer=options[totals.index(best)],
        distractors=numbered(T2_TEMPLATES, 10, rng_for("T2", seed, "distract"), opt=list(options)),
        first_slot=3,
        meta={"context": context, "options": list(options), "attributes": attributes,
              "weights": weights, "scores": scores, "totals": totals},
    )
