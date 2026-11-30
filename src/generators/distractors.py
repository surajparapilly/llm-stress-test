"""Task-specific distractors for the information-overload condition (C2).

Each statement is plausible in context but cannot change the answer:
T1 never mentions the tracked unit's count, T2 only states facts that are not scored
(the base problem says only listed attributes and weights count), T3 only mentions
things outside every clue category, and T4 gives no payoff or probability.
"""

import random

T1_TEMPLATES = (
    "The {place} was repainted {n} weeks ago.",
    "A neighbouring business employs {n} people.",
    "The manager of the {place} has worked there for {n} years.",
    "The car park outside the {place} has {n} spaces.",
    "A safety inspection of the {place} took {n} minutes last month.",
    "The {place} has {n} windows facing the street.",
    "A delivery driver mentioned that the trip to the {place} is {n} kilometres.",
    "The break room at the {place} seats {n} people.",
    "The {place} renewed its cleaning contract for {n} months.",
    "A sign at the entrance of the {place} was last replaced {n} days ago.",
    "The heating at the {place} is serviced every {n} weeks.",
    "The newsletter about the {place} has {n} subscribers.",
    "The {place} opens its front desk at {n} minutes past the hour.",
    "A visitor counted {n} bicycles parked near the {place}.",
    "The phone system at the {place} has {n} extensions.",
)

T2_TEMPLATES = (
    "Option {opt} was first contacted {n} weeks ago.",
    "The brochure for Option {opt} is {n} pages long.",
    "The contact person for Option {opt} joined {n} years ago.",
    "Option {opt} sent a {n}-minute introductory video.",
    "The main office for Option {opt} is on floor {n}.",
    "A colleague has seen the logo for Option {opt} {n} times this month.",
    "The website describing Option {opt} was redesigned {n} months ago.",
    "The meeting about Option {opt} was moved to room {n}.",
    "The file on Option {opt} has reference number {n}.",
    "Option {opt} replied to the first email after {n} hours.",
    "The paperwork for Option {opt} includes {n} signature fields.",
    "Someone from Option {opt} attended a trade fair {n} days ago.",
)

T3_STATEMENTS = (
    "The street was resurfaced last spring.",
    "A postal worker walks down the street every weekday morning.",
    "One chimney on the street was recently repaired.",
    "The bus stop at the end of the road has a new shelter.",
    "A neighbour across the road is learning to play the violin.",
    "The streetlights switch on automatically at dusk.",
    "Rubbish is collected on the street once a week.",
    "A local newspaper once printed a photo of the street.",
    "The pavement outside has a few cracks.",
    "A delivery van often stops around the corner.",
    "The residents held a street party two summers ago.",
    "A large oak tree grows at the far end of the road.",
    "The council plans to repaint the road markings.",
    "Heavy rain sometimes leaves puddles near the kerb.",
    "A window cleaner visits the neighbourhood each month.",
)

T4_STATEMENTS = (
    "The team's meeting room was repainted last month.",
    "The project folder was renamed during a recent tidy-up.",
    "A colleague has just returned from annual leave.",
    "The office coffee supplier changed this quarter.",
    "The briefing document uses the company's new template.",
    "This week's status meeting starts half an hour later than usual.",
    "The shared calendar was migrated to a new system.",
    "A new intern joined the neighbouring department.",
    "The building's lifts are due for routine maintenance.",
    "The printer on the second floor has been replaced.",
    "The team chose a new name for its chat channel.",
    "Desks on this floor were rearranged over the weekend.",
    "The company newsletter goes out on Fridays.",
    "A fire drill is scheduled for some time next month.",
    "The reception area now has two new plants.",
)


def numbered(templates: tuple[str, ...], count: int, rng: random.Random, **slots) -> list[str]:
    chosen = rng.sample(templates, count)
    values = {k: v for k, v in slots.items() if not isinstance(v, (list, tuple))}
    choices = {k: v for k, v in slots.items() if isinstance(v, (list, tuple))}
    return [
        template.format(
            n=rng.randint(2, 90), **values, **{k: rng.choice(v) for k, v in choices.items()}
        )
        for template in chosen
    ]


def plain(statements: tuple[str, ...], count: int, rng: random.Random) -> list[str]:
    return rng.sample(statements, count)
