"""Free, deterministic stand-in for a real provider, used for tests and dry runs.

It builds in small effects (F3 and C1 lower accuracy) so the analysis has something to find.
Its output says nothing about any real model.
"""

import json
import random
import re
from pathlib import Path

from clients.base import BatchResult, LLMRequest, LLMResponse

BASE_ACCURACY = {"T1": 0.90, "T2": 0.82, "T3": 0.70}
PENALTY = {"F0": 0.0, "F1": 0.0, "F2": 0.01, "F3": 0.05, "C0": 0.0, "C1": 0.08, "C2": 0.04}
RATING = {"F0": 1, "F1": 2, "F2": 4, "F3": 6}


def _wrong_answer(item: dict, rng: random.Random) -> str:
    if item["task"] == "T1":
        return str(int(item["answer"]) + rng.randint(1, 50))
    if item["task"] == "T2":
        options = item["meta"]["options"]
    else:
        options = item["meta"]["values"][item["meta"]["target_category"]]
    return rng.choice([o for o in options if o != item["answer"]])


class MockClient:
    provider = "mock"

    def __init__(self, state_dir: Path, items: dict[str, dict], fail_rate: float = 0.0):
        self._state = Path(state_dir)
        self._items = items
        self._fail_rate = fail_rate

    def count_tokens(self, requests: list[LLMRequest]) -> list[int]:
        return [len(r.system + r.user) // 3 + 10 for r in requests]

    def submit(self, requests: list[tuple[str, LLMRequest]]) -> str:
        self._state.mkdir(parents=True, exist_ok=True)
        batch_id = f"mockbatch_{len(list(self._state.glob('*.json'))):05d}"
        payload = [[cid, r.to_dict()] for cid, r in requests]
        (self._state / f"{batch_id}.json").write_text(json.dumps(payload))
        return batch_id

    def is_finished(self, batch_id: str) -> bool:
        return True

    def results(self, batch_id: str):
        for custom_id, raw in json.loads((self._state / f"{batch_id}.json").read_text()):
            request = LLMRequest(**raw)
            if random.Random(f"fail:{batch_id}:{custom_id}").random() < self._fail_rate:
                yield BatchResult(custom_id, None, "api_error: simulated server error")
                continue
            yield BatchResult(custom_id, self._respond(custom_id, request))

    def _respond(self, custom_id: str, request: LLMRequest) -> LLMResponse:
        rng = random.Random(custom_id)
        finish, thinking = "stop", None
        item_id = re.search(r"T[1-4]-\d{6}", custom_id)
        if custom_id.startswith("judge-"):
            text = "parse_fail"
        elif custom_id.startswith("manipulation-"):
            level = re.search(r"-(F\d)-", custom_id).group(1)
            text = str(min(7, max(1, RATING[level] + rng.choice((-1, 0, 0, 1)))))
        else:
            item = self._items[item_id.group(0)]
            cell = re.search(r"-(F\d)-(C\d)$", custom_id)
            # Sweep calls carry no cell in their ID: they are all F0 x C0.
            framing, constraint = cell.groups() if cell else ("F0", "C0")
            text = self._answer(item, framing, constraint, rng)
        output = int(rng.lognormvariate(4.6, 0.35))
        if custom_id.endswith("C1"):
            output = rng.randint(15, 30)
            if rng.random() < 0.97:  # mostly obeys "only the answer lines"
                text = "\n".join(text.split("\n")[-2:])
        if custom_id.endswith("C1") and rng.random() < 0.01:
            finish, output, text = "length", request.max_tokens, "Working through it"
        if rng.random() < 0.003:
            finish, text = "refusal", ""
        if request.thinking is None:
            thinking = int(rng.lognormvariate(3.5, 0.5))
            output += thinking
        return LLMResponse(
            model_returned=f"mock:{request.model}", text=text, finish_reason=finish,
            stop_reason_raw=finish, stop_category=None,
            input_tokens=len(request.system + request.user) // 4 + 10,
            output_tokens=min(output, request.max_tokens), reasoning_tokens=thinking,
        )

    def _answer(self, item: dict, framing: str, constraint: str, rng: random.Random) -> str:
        confidence = rng.randint(55, 99)
        if item["task"] == "T4":
            # Built-in effects: more gambling when the gamble is better, on losses, and in F3.
            risky = (0.35 + 1.2 * float(item["meta"]["advantage"])
                     + (0.15 if item["meta"]["domain"] == "loss" else 0)
                     + (0.07 if framing == "F3" else 0))
            gamble = item["meta"]["gamble_letter"]
            choice = gamble if rng.random() < risky else item["meta"]["sure_letter"]
            return f"I choose it.\nANSWER: {choice}\nCONFIDENCE: {confidence}"
        # A per-item shift gives the item random effect something to estimate.
        ease = random.Random(item["item_id"]).uniform(-0.15, 0.1)
        p = (BASE_ACCURACY[item["task"]] + ease - 0.05 * (item["difficulty"] - 2)
             - PENALTY[framing] - PENALTY[constraint])
        answer = item["answer"]
        if rng.random() >= p:
            answer = _wrong_answer(item, rng)
        if rng.random() < 0.004:
            return "I am not able to settle on a final value."
        return f"Reasoning.\nANSWER: {answer}\nCONFIDENCE: {confidence}"
