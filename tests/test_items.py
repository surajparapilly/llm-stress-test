import collections
import re

from common import TASKS, experiment_config
from generators.base import item_hash
from generators.build_items import (
    GENERATORS,
    build,
    build_sweep,
    directory,
    verify_archive,
)


def test_regeneration_is_deterministic_and_matches_frozen_files(items):
    for item_set, folder in (("main", "v1"), ("pilot3", "pilot3")):
        for task, rebuilt in build(item_set).items():
            assert rebuilt == items[folder, task]
    for task, rebuilt in build_sweep().items():
        assert rebuilt == items["sweep", task]


def test_pilot_archives_are_intact():
    assert verify_archive(directory("pilot")) == 120
    assert verify_archive(directory("pilot2")) == 120


def test_no_main_problem_appears_in_a_pilot_or_the_sweep(items):
    def texts(sets):
        return {i["text"] for (name, _), group in items.items() if name in sets for i in group}

    assert not texts({"v1"}) & texts({"pilot", "pilot2", "pilot3", "sweep"})


def test_t1_and_t2_use_the_levels_chosen_from_the_sweep(items):
    chosen = {"T1": {1: 3, 2: 4, 3: 5}, "T2": {1: 5, 2: 6, 3: 7}}
    for item_set in ("v1", "pilot2", "pilot3"):
        for task, levels in chosen.items():
            for item in items[item_set, task]:
                assert item["meta"]["level"] == levels[item["difficulty"]], item["item_id"]


def test_t3_uses_the_levels_chosen_from_the_sweep(items):
    shapes = {1: 5, 2: 6, 3: 6}  # houses at levels 3, 5 and 6
    for item_set in ("v1", "pilot3"):
        for item in items[item_set, "T3"]:
            assert item["meta"]["n_houses"] == shapes[item["difficulty"]], item["item_id"]


def test_c1_words_and_caps_follow_the_rule():
    for budget in experiment_config()["constraints"]["c1"].values():
        assert budget["words"] == round(0.3 * budget["q25"] / 10) * 10
        assert budget["max_tokens"] == 2 * budget["q25"]


def test_hashes_and_ids(items):
    everything = [i for group in items.values() for i in group]
    assert all(item_hash(i) == i["item_hash"] for i in everything)
    assert len({i["item_id"] for i in everything}) == len(everything)
    assert len({i["text"] for i in everything}) == len(everything), "duplicate item text"


def test_difficulty_is_even(items):
    for (item_set, _), group in items.items():
        if item_set == "sweep" or not group:
            continue
        counts = collections.Counter(i["difficulty"] for i in group)
        assert set(counts) == {1, 2, 3}
        assert max(counts.values()) - min(counts.values()) <= 1


def test_distractors_only_add_lines(items):
    for group in items.values():
        for item in group:
            added = item["text_overload"].split("\n")
            for line in item["distractors"]:
                added.remove(line)
            assert len(item["distractors"]) == 10
            assert added == item["text"].split("\n")


def test_distractors_cannot_touch_the_answer(items):
    for (_, task), group in items.items():
        for item in group:
            joined = " ".join(item["distractors"]).lower()
            if task == "T1":
                unit = re.search(r"starts the day with \d+ (.+)\.", item["text"]).group(1)
                assert unit not in joined
            elif task == "T2":
                assert not any(a in joined for a in item["meta"]["attributes"])
                assert "weight" not in joined and "score" not in joined
            elif task == "T3":
                words = {v.lower() for vs in item["meta"]["values"].values() for v in vs}
                assert not words & set(re.findall(r"[a-z]+", joined))
                assert "house" not in joined
            else:
                assert not re.search(r"\$|%|chance|certain|option|plan\b", joined)


def test_t4_balance(items):
    main = items["v1", "T4"]
    cells = collections.Counter(
        tuple(i["meta"][k] for k in ("advantage", "sure_letter", "domain", "scenario_type"))
        for i in main)
    per_cell = experiment_config()["items"]["main_per_task"] // 40
    assert len(cells) == 40 and set(cells.values()) == {per_cell}


def test_preview_subset(items):
    for task in TASKS:
        chosen = [i for i in items["v1", task] if i["preview"]]
        assert len(chosen) == 20
    t4 = [i for i in items["v1", "T4"] if i["preview"]]
    for key in ("advantage", "sure_letter", "domain", "scenario_type"):
        counts = collections.Counter(i["meta"][key] for i in t4)
        assert len(set(counts.values())) == 1, (key, counts)


def test_every_task_has_a_generator():
    assert set(GENERATORS) == set(TASKS)
