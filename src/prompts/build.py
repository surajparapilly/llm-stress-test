"""Prompt assembly: [FRAME] + [TASK (+ distractors in C2)] + [FORMAT]."""

import math
import random
from functools import cache
from pathlib import Path

from common import CONSTRAINTS, FRAMINGS, experiment_config, load_yaml

FRAMES_PATH = Path(__file__).with_name("frames.yaml")


@cache
def frames() -> dict[str, list[str]]:
    return load_yaml(FRAMES_PATH)


def paraphrase_assignment(items: list[dict]) -> dict[str, int]:
    """Give each item one paraphrase index, balanced within each task and difficulty.

    The same index is used at every framing level, so it is fixed in within-item contrasts.
    """
    seed = experiment_config()["seeds"]["frames"]
    assignment: dict[str, int] = {}
    for task in sorted({i["task"] for i in items}):
        rng = random.Random(f"{seed}:{task}")
        group = sorted((i for i in items if i["task"] == task), key=lambda i: i["item_id"])
        rng.shuffle(group)
        group.sort(key=lambda i: i["difficulty"])  # stable: random order within difficulty
        count = len(frames()["F0"])
        for rank, item in enumerate(group):
            assignment[item["item_id"]] = rank % count
    return assignment


def word_limit(cap_tokens: int) -> int:
    ratio = experiment_config()["constraints"]["c1_words_per_token"]
    return max(1, math.floor(cap_tokens * ratio))


def render(item: dict, framing: str, constraint: str, paraphrase: int,
           c1_cap: int | None = None, c1_words: int | None = None) -> dict:
    """Return the full prompt and its output-token cap for one cell."""
    if framing not in FRAMINGS or constraint not in CONSTRAINTS:
        raise ValueError(f"unknown cell {framing}/{constraint}")
    config = experiment_config()
    task_text = item["text_overload"] if constraint == "C2" else item["text"]
    format_block = config["format_suffix"]
    max_tokens = config["constraints"]["default_max_tokens"]
    if constraint == "C1":
        if c1_cap is None:
            raise ValueError("C1 needs a calibrated cap; run calibration first")
        max_tokens = c1_cap
        words = c1_words if c1_words is not None else word_limit(c1_cap)
        format_block = f"Respond in at most {words} words.\n{format_block}"
    return {
        "system_prompt": config["system_prompt"],
        "user_prompt": "\n\n".join([frames()[framing][paraphrase], task_text, format_block]),
        "frame_paraphrase_id": f"{framing}-{paraphrase}",
        "max_tokens": max_tokens,
    }
