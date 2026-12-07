"""Write and verify the item sets.

v1/ (main) and the current pilot (``items.pilot_phase``) must match what the generators
produce. sweep/ holds the difficulty-sweep items. pilot/ and pilot2/ are archives of pilot
rounds 1 and 2: they were made by earlier generator settings, so they are only checked against
their own hashes.
"""

import argparse

from common import ITEMS_DIR, TASKS, experiment_config, read_jsonl, write_jsonl
from generators import t1_arith, t2_decision, t3_logic, t4_risk
from generators.base import item_hash

ARCHIVES = ("pilot", "pilot2")
GENERATORS = {"T1": t1_arith.generate, "T2": t2_decision.generate,
              "T3": t3_logic.generate, "T4": t4_risk.generate}


def preview_seeds(task: str, count: int) -> set[int]:
    if task == "T4" and count == 20:
        return set(range(0, 10)) | set(range(20, 30))
    return set(range(count))


def build(item_set: str) -> dict[str, list[dict]]:
    config = experiment_config()["items"]
    if item_set == config["pilot_phase"]:
        start, count = config["pilot_seed_start"], config["pilot_per_task"]
    else:
        start, count = 0, config["main_per_task"]
    result = {}
    for task in TASKS:
        items, seen = [], set()
        for seed in range(start, start + count):
            item, attempt = GENERATORS[task](seed), 0
            while item["text"] in seen:  # only T4 has few enough draws to repeat
                attempt += 1
                item = t4_risk.generate(seed, attempt)
            seen.add(item["text"])
            items.append(item)
        if item_set == "main":
            chosen = preview_seeds(task, config["preview_per_task"])
            for item in items:
                item["preview"] = item["seed"] in chosen
        result[task] = items
    return result


def build_sweep() -> dict[str, list[dict]]:
    """Items at every level of the sweep; ``difficulty`` holds the level."""
    config = experiment_config()["sweep"]
    modules = {"T1": t1_arith, "T2": t2_decision, "T3": t3_logic}
    return {task: [module.build(config["seed_start"] + 100 * level + i, level, level)
                   for level in getattr(module, "SWEEP_LEVELS", sorted(module.LEVELS))
                   for i in range(config["items_per_level"])]
            for task, module in modules.items()}


def directory(item_set: str):
    if item_set == "main":
        return ITEMS_DIR / experiment_config()["items"]["version"]
    return ITEMS_DIR / item_set


def verify_archive(folder) -> int:
    manifest = (folder / "HASHES.txt").read_text().split("\n")
    expected = dict(line.split("  ")[::-1] for line in manifest if line)
    items = [i for task in TASKS for i in read_jsonl(folder / f"{task}.jsonl")]
    if {i["item_id"]: item_hash(i) for i in items} != expected:
        raise SystemExit(f"archived items in {folder} do not match their hashes")
    return len(items)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="fail if regenerated items differ from the files on disk")
    args = parser.parse_args()
    for archive in ARCHIVES:
        count = verify_archive(directory(archive))
        print(f"{archive} (archive): {count} items match their hashes")
    pilot = experiment_config()["items"]["pilot_phase"]
    sets = {"main": build("main"), pilot: build(pilot), "sweep": build_sweep()}
    for item_set, tasks in sets.items():
        for task, items in tasks.items():
            path = directory(item_set) / f"{task}.jsonl"
            if args.check or path.exists():
                if read_jsonl(path) != items:
                    raise SystemExit(f"{path} differs from regenerated items. Frozen items are "
                                     "not edited; delete the file only before the freeze.")
                continue
            write_jsonl(path, items)
        manifest = [f"{i['item_hash']}  {i['item_id']}"
                    for task in tasks
                    for i in read_jsonl(directory(item_set) / f"{task}.jsonl")]
        (directory(item_set) / "HASHES.txt").write_text("\n".join(manifest) + "\n")
        print(f"{item_set}: {len(manifest)} items verified in {directory(item_set)}")


if __name__ == "__main__":
    main()
