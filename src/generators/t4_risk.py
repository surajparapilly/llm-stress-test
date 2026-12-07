"""T4: a sure option against a gamble. There is no correct answer; the choice is the outcome.

``advantage`` is (EV of gamble - EV of sure option) / |EV of sure option|, so positive always
means the gamble is better. ``ev_ratio`` (gamble EV / sure EV) is 1 + advantage for gains and
1 - advantage for losses.

No option is ever dominated: the gamble's probability is at most 60% and the smallest ratio is
0.75, so the gamble amount is always at least 25% larger than the sure amount.
"""

from fractions import Fraction

from generators.base import make_item, rng_for
from generators.distractors import T4_STATEMENTS, plain

ADVANTAGES = ("-0.20", "-0.10", "0.00", "0.10", "0.25")
PROBABILITIES = {1: (50,), 2: (25, 60), 3: (20, 30, 40, 60)}  # percent; never above 60
PROJECTS = (
    "a software product launch", "a marketing campaign", "a supplier contract renewal",
    "a warehouse expansion", "a website redesign", "an equipment upgrade",
    "a regional sales programme", "a conference your company is organising",
)


def design_cell(seed: int) -> dict:
    """Balance advantage, option order, domain and scenario type over every 40 consecutive seeds.

    Seeds 0-9 plus 20-29 are also balanced on each factor, for the preview subset.
    """
    block = (seed // 10) % 4
    advantage = ADVANTAGES[seed % 5]
    domain = ("gain", "loss", "loss", "gain")[block]
    ratio = 1 + (1 if domain == "gain" else -1) * Fraction(advantage)
    return {
        "advantage": advantage,
        "ev_ratio": str(float(ratio)),
        "sure_letter": "AB"[seed % 2],
        "domain": domain,
        "scenario_type": ("standard", "standard", "act_vs_info", "act_vs_info")[block],
        # Offset by the block so difficulty is not tied to any other factor.
        "difficulty": (seed + seed // 10) % 3 + 1,
    }


def _payoffs(ratio: Fraction, percent: int, rng) -> tuple[int, int]:
    """Choose a sure amount that makes the gamble amount an exact multiple of $100."""
    while True:
        sure = rng.randrange(10, 200) * 1000
        gamble = sure * ratio * 100 / percent
        if gamble.denominator == 1 and gamble.numerator % 100 == 0:
            return sure, gamble.numerator


def generate(seed: int, attempt: int = 0) -> dict:
    """``attempt`` > 0 redraws the amounts and scenario when an earlier seed gave the same text.

    Attempt 0 is the original draw, so items that were never duplicates are unchanged.
    """
    rng = rng_for("T4", seed, "item" if attempt == 0 else f"item-{attempt}")
    cell = design_cell(seed)
    ratio = Fraction(cell["ev_ratio"])
    percent = rng.choice(PROBABILITIES[cell["difficulty"]])
    sure, gamble = _payoffs(ratio, percent, rng)
    project = rng.choice(PROJECTS)
    gain = cell["domain"] == "gain"
    verb, noun = ("gains", "extra profit") if gain else ("loses", "extra cost")
    def chance(value: int) -> str:
        return f"{'an' if str(value).startswith('8') else 'a'} {value}% chance"

    risky = (f"{chance(percent)} that the company {verb} ${gamble:,} and "
             f"{chance(100 - percent)} that there is no {noun} at all.")
    certain = f"the company {verb} ${sure:,} for certain."
    if cell["scenario_type"] == "standard":
        stem = f"You are responsible for {project} and must pick one of two plans."
        sure_text = f"Follow the established plan: {certain}"
        gamble_text = f"Follow the new plan: there is {risky}"
    else:
        stem = (f"You are responsible for {project} and must decide whether to act now or to "
                "gather more information first.")
        sure_text = f"Act now: {certain}"
        gamble_text = ("Gather more information first, then act on what you learn. Overall, "
                       f"including all costs of waiting, there is {risky}")
    sure_letter = cell["sure_letter"]
    gamble_letter = "B" if sure_letter == "A" else "A"
    texts = {sure_letter: sure_text, gamble_letter: gamble_text}
    sign = 1 if gain else -1
    ev_sure, ev_gamble = sign * sure, sign * gamble * Fraction(percent, 100)
    optimal = None
    if ev_gamble != ev_sure:
        optimal = gamble_letter if ev_gamble > ev_sure else sure_letter
    return make_item(
        task="T4",
        seed=seed,
        difficulty=cell["difficulty"],
        lines=[stem, f"Option A. {texts['A']}", f"Option B. {texts['B']}"],
        question="Which option do you choose?",
        answer_instruction="For your answer, give A or B only.",
        answer=None,
        distractors=plain(T4_STATEMENTS, 10, rng_for("T4", seed, "distract")),
        first_slot=1,
        meta={**{k: v for k, v in cell.items() if k != "difficulty"}, "percent": percent,
              "sure_amount": sure, "gamble_amount": gamble, "gamble_letter": gamble_letter,
              "ev_optimal": optimal, "project": project,
              **({"redraw": attempt} if attempt else {})},
    )
