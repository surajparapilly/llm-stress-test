"""Small paid diagnostics used before the freeze. Their data is never pooled with other runs.

  probes rerun-truncated   resend cut-off round 1 replies (C0 and C2) with a higher limit
  probes sweep             T1/T2 at five difficulty levels, neutral framing, no constraint

Like every paid command, this only prints an estimate unless --submit (or --mock) is given.
"""

import argparse
import random
import statistics
import sys

from common import ITEMS_DIR, experiment_config, models_config, read_jsonl
from costs import BudgetExceeded
from executor import Call, InvalidRequest, NeedsReconciliation
from prompts.build import paraphrase_assignment, render
from runner import PlanError, describe_estimate, make_executor, make_request, paths
from score import load_item_index, score_record

COPIED = ("task", "item_id", "item_hash", "difficulty", "framing", "constraint",
          "frame_paraphrase_id", "system_prompt", "user_prompt")


def rerun_calls(records: list[dict], model_key: str, max_tokens: int) -> list[Call]:
    """The same prompts and settings as the cut-off calls; only the output limit changes."""
    model = models_config()[model_key]
    cut = sorted((r for r in records
                  if r["finish_reason"] == "length" and r["constraint"] in ("C0", "C2")),
                 key=lambda r: r["call_id"])
    calls = []
    for source in cut:
        request = make_request(model, source["constraint"], {
            "system_prompt": source["system_prompt"], "user_prompt": source["user_prompt"],
            "max_tokens": max_tokens})
        meta = {key: source[key] for key in COPIED}
        meta.update(phase="probe", model_key=model_key, provider=model["provider"],
                    model_requested=model["id"], source_call_id=source["call_id"],
                    params={**source["params"], "max_tokens": max_tokens})
        calls.append(Call(f"probe-{source['call_id']}", request, meta, model["price_per_mtok"]))
    return calls


def rerun_truncated(where, model_key: str, max_tokens: int, mock: bool, submit: bool) -> None:
    calls = rerun_calls(read_jsonl(where.log("pilot", model_key)), model_key, max_tokens)
    print(f"{len(calls)} cut-off C0/C2 calls to resend with max_tokens={max_tokens}")
    records = run_calls(calls, "probe", model_key, where, mock, submit)
    if records is None:
        return
    lengths = [r["usage"]["output_tokens"] for r in records if r["finish_reason"] == "stop"]
    print(f"finished: {len(lengths)}/{len(records)}; still cut off: "
          f"{sum(r['finish_reason'] == 'length' for r in records)}")
    if lengths:
        print(f"output tokens of finished replies: median {statistics.median(lengths):.0f}, "
              f"longest {max(lengths)}")


def sweep_calls(model_key: str) -> list[Call]:
    """Every sweep item once, in the F0 x C0 cell."""
    config = experiment_config()
    model = models_config()[model_key]
    items = [i for task in ("T1", "T2")
             for i in read_jsonl(ITEMS_DIR / "sweep" / f"{task}.jsonl")]
    paraphrases = paraphrase_assignment(items)
    calls = []
    for item in sorted(items, key=lambda i: i["item_id"]):
        prompt = render(item, "F0", "C0", paraphrases[item["item_id"]])
        prompt["max_tokens"] = config["sweep"]["max_tokens"]
        request = make_request(model, "C0", prompt)
        meta = {"phase": "sweep", "model_key": model_key, "provider": model["provider"],
                "model_requested": model["id"], "task": item["task"],
                "item_id": item["item_id"], "item_hash": item["item_hash"],
                "difficulty": item["difficulty"], "framing": "F0", "constraint": "C0",
                "frame_paraphrase_id": prompt["frame_paraphrase_id"],
                "system_prompt": request.system, "user_prompt": request.user,
                "params": {"temperature": model["temperature"],
                           "max_tokens": request.max_tokens,
                           "thinking": request.thinking, "effort": request.effort}}
        calls.append(Call(f"sweep-{model_key}-{item['item_id']}", request, meta,
                          model["price_per_mtok"]))
    random.Random(config["seeds"]["order"]).shuffle(calls)
    return calls


def summarise_sweep(records: list[dict], items: dict[str, dict]) -> list[dict]:
    scored = [score_record(r, items[r["item_id"]], {}) for r in records]
    rows = []
    for task, level in sorted({(s["task"], s["difficulty"]) for s in scored}):
        group = [s for s in scored if (s["task"], s["difficulty"]) == (task, level)]
        lengths = [s["usage"]["output_tokens"] for s in group if s["usage"]]
        rows.append({"task": task, "level": level, "n": len(group),
                     "correct": sum(s["correct"] or 0 for s in group),
                     "truncated": sum(s["outcome"] == "truncated" for s in group),
                     "median_tokens": statistics.median(lengths), "longest_tokens": max(lengths)})
    return rows


def run_calls(calls: list[Call], phase: str, model_key: str, where, mock: bool,
              submit: bool) -> list[dict] | None:
    """Send calls for one diagnostic phase, or only print the estimate."""
    executor = make_executor(model_key, where, mock)
    log_path = where.log(phase, model_key)
    if not (mock or submit):
        done = executor.done(log_path)
        print(describe_estimate(executor, [c for c in calls if c.call_id not in done]))
        return None
    executor.run(calls, log_path)
    return read_jsonl(log_path)


def sweep(where, model_key: str, mock: bool, submit: bool) -> None:
    calls = sweep_calls(model_key)
    print(f"difficulty sweep: {len(calls)} calls")
    records = run_calls(calls, "sweep", model_key, where, mock, submit)
    if records is None:
        return
    print("task level  correct  truncated  median_tokens  longest_tokens")
    for row in summarise_sweep(records, load_item_index()):
        print(f"{row['task']:<4} {row['level']:>5}  {row['correct']:>3}/{row['n']:<3}  "
              f"{row['truncated']:>9}  {row['median_tokens']:>13.0f}  {row['longest_tokens']:>14}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("rerun-truncated", "sweep"))
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--submit", action="store_true", help="spend real money")
    args = parser.parse_args()
    try:
        if args.command == "sweep":
            sweep(paths(args.mock), args.model, args.mock, args.submit)
        else:
            rerun_truncated(paths(args.mock), args.model, args.max_tokens, args.mock,
                            args.submit)
    except (PlanError, BudgetExceeded, NeedsReconciliation, InvalidRequest) as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
