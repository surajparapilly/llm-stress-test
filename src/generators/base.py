"""Item construction shared by all generators."""

import json
import random

from common import sha256_text


def rng_for(task: str, seed: int, purpose: str = "item") -> random.Random:
    # String seeding is stable across processes and platforms.
    return random.Random(f"{task}:{seed}:{purpose}")


def difficulty_for(seed: int) -> int:
    return seed % 3 + 1


def mix_in(lines: list[str], extras: list[str], rng: random.Random, first_slot: int) -> list[str]:
    """Insert extras at random positions, keeping the original lines in order.

    Positions before ``first_slot`` (the problem's introduction) are never used.
    """
    slots = sorted(rng.randint(first_slot, len(lines)) for _ in extras)
    mixed, queue = [], list(zip(slots, extras, strict=True))
    for index in range(len(lines) + 1):
        while queue and queue[0][0] == index:
            mixed.append(queue.pop(0)[1])
        if index < len(lines):
            mixed.append(lines[index])
    return mixed


def make_item(
    *,
    task: str,
    seed: int,
    difficulty: int,
    lines: list[str],
    question: str,
    answer_instruction: str,
    answer: str | None,
    distractors: list[str],
    first_slot: int,
    meta: dict,
) -> dict:
    mixed = mix_in(lines, distractors, rng_for(task, seed, "mix"), first_slot)
    tail = [question, answer_instruction]
    item = {
        "item_id": f"{task}-{seed:06d}",
        "task": task,
        "seed": seed,
        "difficulty": difficulty,
        "text": "\n".join(lines + tail),
        "text_overload": "\n".join(mixed + tail),
        "distractors": distractors,
        "answer": answer,
        "meta": meta,
    }
    item["item_hash"] = item_hash(item)
    return item


def item_hash(item: dict) -> str:
    payload = {k: v for k, v in item.items() if k not in ("item_hash", "preview")}
    return sha256_text(json.dumps(payload, sort_keys=True, ensure_ascii=False))
