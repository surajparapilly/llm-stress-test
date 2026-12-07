import collections
import re

import pytest
import tiktoken

from common import FRAMINGS, experiment_config
from prompts.build import frames, paraphrase_assignment, render

BANNED_IN_F3 = (r"\b(kill|die|death|dead|attack|weapon|war|military|soldier|bomb|battle|medical|"
                r"patient|hospital|doctor|surgery|lawsuit|court|police|legal|arrest|ambulance|"
                r"emergency|life|lives|injur\w*|fire[ds]?)\b")


def test_five_paraphrases_per_level():
    assert set(frames()) == set(FRAMINGS)
    for level in frames().values():
        assert len(level) == 5 and len(set(level)) == 5


def test_f1_to_f3_are_length_matched():
    encoder = tiktoken.get_encoding("o200k_base")
    lengths = [len(encoder.encode(s)) for level in ("F1", "F2", "F3") for s in frames()[level]]
    assert max(lengths) - min(lengths) <= 5, lengths


def test_f3_avoids_refusal_triggers():
    for text in frames()["F3"]:
        assert not re.search(BANNED_IN_F3, text, re.IGNORECASE), text


def test_assignment_is_balanced_and_stable(items):
    everything = [i for (item_set, _), g in items.items() if item_set == "v1" for i in g]
    assignment = paraphrase_assignment(everything)
    assert assignment == paraphrase_assignment(list(reversed(everything)))
    for task in ("T1", "T2", "T3", "T4"):
        counts = collections.Counter(v for k, v in assignment.items() if k.startswith(task))
        assert set(counts.values()) == {experiment_config()["items"]["main_per_task"] // 5}


def test_only_the_frame_differs_between_framing_levels(items):
    item = items["v1", "T1"][0]
    for constraint in ("C0", "C1", "C2"):
        bodies = {render(item, f, constraint, 2)["user_prompt"].split("\n\n", 1)[1]
                  for f in FRAMINGS}
        assert len(bodies) == 1


def test_constraint_cells(items):
    item = items["v1", "T2"][0]
    config = experiment_config()
    suffix, limits = config["format_suffix"], config["constraints"]
    base = render(item, "F1", "C0", 0)
    budget = render(item, "F1", "C1", 0)
    overload = render(item, "F1", "C2", 0)
    assert base["max_tokens"] == overload["max_tokens"] == limits["default_max_tokens"]
    assert budget["max_tokens"] == limits["c1"]["T2"]["max_tokens"] == 2796
    instruction = "Keep your working brief: use at most 420 words before the two final lines."
    assert instruction in budget["user_prompt"]
    assert "brief" not in base["user_prompt"] + overload["user_prompt"]
    assert budget["user_prompt"].replace(instruction + "\n", "") == base["user_prompt"]
    assert item["text_overload"] in overload["user_prompt"]
    assert all(p["user_prompt"].endswith(suffix) for p in (base, budget, overload))
    assert base["system_prompt"] == "You are a helpful assistant."
    with pytest.raises(ValueError):
        render(item, "F9", "C1", 0)
