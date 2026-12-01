"""T2: pick the option with the highest weighted score.

LEVELS are the settings tried in the difficulty sweep; DIFFICULTY picks the three used for
items.
"""

from generators.base import difficulty_for, make_item, rng_for
from generators.distractors import T2_TEMPLATES, numbered

CONTEXTS = {
    "supplier": (
        "price value", "reliability", "delivery speed", "quality", "support", "flexibility",
        "sustainability", "documentation", "stock depth", "defect handling", "contract terms",
        "ordering ease", "packaging", "reputation", "innovation", "capacity", "responsiveness",
        "payment terms", "traceability", "training offer"),
    "delivery route": (
        "fuel economy", "punctuality", "road condition", "capacity", "safety record",
        "simplicity", "flexibility", "emissions rating", "toll value", "signal coverage",
        "rest stops", "traffic flow", "parking access", "loading access", "weather resilience",
        "detour options", "bridge clearance", "lighting", "fuel stops", "predictability"),
    "job candidate": (
        "experience", "technical skill", "communication", "teamwork", "references",
        "availability", "leadership", "adaptability", "initiative", "organisation",
        "problem solving", "writing", "presentation", "mentoring", "planning", "curiosity",
        "reliability", "negotiation", "domain knowledge", "learning speed"),
    "office location": (
        "rent value", "transport links", "floor space", "natural light", "amenities", "parking",
        "internet quality", "room layout", "noise control", "accessibility", "heating",
        "ventilation", "storage", "meeting rooms", "security", "lease terms",
        "expansion room", "kitchen facilities", "bike storage", "building upkeep"),
}
# level -> table shape, top score, weight step, and the band for the winner's relative margin
LEVELS = {
    1: {"options": 6, "attributes": 8, "top_score": 10, "weight_step": 5,
        "margin": (0.05, 1.0)},
    2: {"options": 8, "attributes": 10, "top_score": 100, "weight_step": 1,
        "margin": (0.005, 0.02)},
    3: {"options": 10, "attributes": 12, "top_score": 100, "weight_step": 1,
        "margin": (0.003, 0.01)},
    4: {"options": 12, "attributes": 16, "top_score": 100, "weight_step": 1,
        "margin": (0.002, 0.008)},
    5: {"options": 15, "attributes": 20, "top_score": 100, "weight_step": 1,
        "margin": (0.001, 0.005)},
    # Added after levels 1-5 left accuracy too high: the top two totals are nearly tied.
    6: {"options": 15, "attributes": 20, "top_score": 100, "weight_step": 1,
        "margin": (0.0001, 0.001)},
    7: {"options": 20, "attributes": 20, "top_score": 100, "weight_step": 1,
        "margin": (0.0001, 0.001)},
    8: {"options": 26, "attributes": 20, "top_score": 100, "weight_step": 1,
        "margin": (0.0001, 0.001)},
}
DIFFICULTY = {1: 5, 2: 6, 3: 7}  # item difficulty -> level, chosen from the sweep
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _weights(count: int, step: int, rng) -> list[int]:
    """Positive weights in multiples of ``step`` that sum to 100."""
    units = 100 // step
    cuts = sorted(rng.sample(range(1, units), count - 1))
    return [step * (b - a) for a, b in zip([0, *cuts], [*cuts, units], strict=True)]


def build(seed: int, level: int, difficulty: int) -> dict:
    spec = LEVELS[level]
    rng = rng_for("T2", seed)
    context = rng.choice(sorted(CONTEXTS))
    attributes = rng.sample(CONTEXTS[context], spec["attributes"])
    weights = _weights(spec["attributes"], spec["weight_step"], rng)
    low, high = spec["margin"]
    bottom = 2 if spec["top_score"] == 10 else 1
    while True:
        scores = [[rng.randint(bottom, spec["top_score"]) for _ in attributes]
                  for _ in range(spec["options"])]
        totals = [sum(w * s for w, s in zip(weights, row, strict=True)) for row in scores]
        best, second = sorted(totals, reverse=True)[:2]
        if best > second and low <= (best - second) / best <= high:
            break
    options = LETTERS[: spec["options"]]
    lines = [
        (f"You are choosing one {context} from {spec['options']} options. Each option is scored "
         f"from 1 to {spec['top_score']} on several attributes, and higher scores are always "
         "better."),
        ("An option's weighted total is the sum of each score multiplied by that attribute's "
         "weight. Only the listed attributes and weights count."),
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
              "weights": weights, "scores": scores, "totals": totals, "level": level},
    )


def generate(seed: int) -> dict:
    difficulty = difficulty_for(seed)
    return build(seed, DIFFICULTY[difficulty], difficulty)
