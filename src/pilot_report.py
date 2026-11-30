"""Check the pilot gates and re-project the total cost from real token counts."""

import argparse
import statistics

from common import CONSTRAINTS, TASKS, experiment_config, models_config
from runner import load_items, paths
from score import score_phase

CELLS_PER_ITEM = 12


def parse_success(scored: list[dict]) -> float:
    """Share of replies that finished normally and have a readable answer.

    Truncated and refused replies are reported separately, not counted as parser failures.
    """
    finished = [s for s in scored if s["finish_reason"] == "stop"]
    return sum(s["outcome"] == "answered" for s in finished) / len(finished) if finished else 0.0


def reproject(scored: list[dict]) -> dict[str, float]:
    """Expected cost of the main runs, from mean pilot tokens in each constraint cell.

    The preview figure reuses the main model's token counts. It is only a rough guide: a
    reasoning model also bills thinking tokens.
    """
    means = {}
    for constraint in CONSTRAINTS:
        rows = [s["usage"] for s in scored if s["constraint"] == constraint and s["usage"]]
        if not rows:
            return {}
        means[constraint] = (statistics.mean(u["input_tokens"] for u in rows),
                             statistics.mean(u["output_tokens"] for u in rows))
    result = {}
    for key, model in models_config().items():
        per_constraint = len(load_items("main", model)) * CELLS_PER_ITEM / len(CONSTRAINTS)
        price = model["price_per_mtok"]
        result[key] = sum(per_constraint * (i * price["input"] + o * price["output"]) / 1e6
                          for i, o in means.values())
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()
    config = experiment_config()
    where = paths(args.mock)
    scored = score_phase("pilot", where)
    if not scored:
        raise SystemExit("no pilot logs yet")
    success, needed = parse_success(scored), config["gates"]["min_parse_success"]
    print(f"calls logged: {len(scored)}; permanently failed: "
          f"{sum(s['outcome'] == 'api_error' for s in scored)}")
    print(f"parse success: {success:.2%} (gate {needed:.0%}) "
          f"{'PASS' if success >= needed else 'FAIL'}")
    print("\ntask constraint     n  accuracy  truncated  refused  mean_output_tokens")
    for task in TASKS:
        for constraint in CONSTRAINTS:
            rows = [s for s in scored if s["task"] == task and s["constraint"] == constraint]
            if not rows:
                continue
            graded = [s["correct"] for s in rows if s["correct"] is not None]
            accuracy = f"{statistics.mean(graded):.1%}" if graded else "-"
            tokens = statistics.mean(s["usage"]["output_tokens"] for s in rows if s["usage"])
            share = {k: sum(s["outcome"] == k for s in rows) / len(rows)
                     for k in ("truncated", "refused")}
            print(f"{task:<4} {constraint:<10} {len(rows):>5}  {accuracy:>8}  "
                  f"{share['truncated']:>9.1%}  {share['refused']:>7.1%}  {tokens:>18.0f}")
    spent = sum(s.get("cost_usd") or 0 for s in scored)
    print(f"\npilot cost from usage: ${spent:.4f}")
    projections = reproject(scored)
    if projections:
        for key, value in projections.items():
            print(f"projected {key} main run (expected, not worst case): ${value:.2f}")
        total = spent + sum(projections.values())
        print(f"projected total: ${total:.2f} against a ${config['budget']['budget_usd']:.2f} cap")


if __name__ == "__main__":
    main()
