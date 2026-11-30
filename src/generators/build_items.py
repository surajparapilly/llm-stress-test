"""Write the frozen item sets: data/items/v1/ (main) and data/items/pilot/."""

import argparse

from common import ITEMS_DIR, TASKS, experiment_config, write_jsonl
from generators import t1_arith, t2_decision, t3_logic, t4_risk

GENERATORS = {"T1": t1_arith.generate, "T2": t2_decision.generate,
              "T3": t3_logic.generate, "T4": t4_risk.generate}


def preview_seeds(task: str, count: int) -> set[int]:
    if task == "T4" and count == 20:
        return set(range(0, 10)) | set(range(20, 30))
    return set(range(count))


def build(item_set: str) -> dict[str, list[dict]]:
    config = experiment_config()["items"]
    if item_set == "pilot":
        start, count = config["pilot_seed_start"], config["pilot_per_task"]
    else:
        start, count = 0, config["main_per_task"]
    result = {}
    for task in TASKS:
        items = [GENERATORS[task](seed) for seed in range(start, start + count)]
        if item_set != "pilot":
            chosen = preview_seeds(task, config["preview_per_task"])
            for item in items:
                item["preview"] = item["seed"] in chosen
        result[task] = items
    return result


def directory(item_set: str):
    return ITEMS_DIR / ("pilot" if item_set == "pilot" else experiment_config()["items"]["version"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="fail if regenerated items differ from the files on disk")
    args = parser.parse_args()
    from common import read_jsonl

    for item_set in ("main", "pilot"):
        for task, items in build(item_set).items():
            path = directory(item_set) / f"{task}.jsonl"
            if args.check or path.exists():
                if read_jsonl(path) != items:
                    raise SystemExit(f"{path} differs from regenerated items. Frozen items are "
                                     "not edited; delete the file only before the freeze.")
                continue
            write_jsonl(path, items)
        manifest = [f"{i['item_hash']}  {i['item_id']}"
                    for task in TASKS
                    for i in read_jsonl(directory(item_set) / f"{task}.jsonl")]
        (directory(item_set) / "HASHES.txt").write_text("\n".join(manifest) + "\n")
        print(f"{item_set}: {len(manifest)} items verified in {directory(item_set)}")


if __name__ == "__main__":
    main()
