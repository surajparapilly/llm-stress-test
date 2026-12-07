"""Prompt assembly: [FRAME] + [TASK (+ distractors in C2)] + [FORMAT]."""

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


def render(item: dict, framing: str, constraint: str, paraphrase: int) -> dict:
    """Return the full prompt and its output-token cap for one cell."""
    if framing not in FRAMINGS or constraint not in CONSTRAINTS:
        raise ValueError(f"unknown cell {framing}/{constraint}")
    config = experiment_config()
    limits = config["constraints"]
    task_text = item["text_overload"] if constraint == "C2" else item["text"]
    format_block = config["format_suffix"]
    max_tokens = limits["default_max_tokens"]
    if constraint == "C1":
        budget = limits["c1"][item["task"]]
        max_tokens = budget["max_tokens"]
        instruction = limits["c1_instruction"].format(words=budget["words"])
        format_block = f"{instruction}\n{format_block}"
    return {
        "system_prompt": config["system_prompt"],
        "user_prompt": "\n\n".join([frames()[framing][paraphrase], task_text, format_block]),
        "frame_paraphrase_id": f"{framing}-{paraphrase}",
        "max_tokens": max_tokens,
    }
