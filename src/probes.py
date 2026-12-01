"""Small paid diagnostics used before the freeze. Their data is never pooled with other runs.

  probes rerun-truncated   resend cut-off pilot replies (C0 and C2) with a higher limit

Like every paid command, this only prints an estimate unless --submit (or --mock) is given.
"""

import argparse
import statistics
import sys

from common import experiment_config, models_config, read_jsonl
from costs import BudgetExceeded
from executor import Call, InvalidRequest, NeedsReconciliation
from runner import PlanError, make_executor, make_request, paths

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
    executor = make_executor(model_key, where, mock)
    log_path = where.log("probe", model_key)
    if not (mock or submit):
        done = executor.done(log_path)
        pending = [c for c in calls if c.call_id not in done]
        projected = executor.project(pending)[0] if pending else 0.0
        print(f"committed ${executor.spent():.4f} + worst case ${projected:.4f} "
              f"(stop at ${experiment_config()['budget']['stop_at_usd']:.2f}). "
              "Add --submit to send; this was a free estimate.")
        return
    executor.run(calls, log_path)
    records = read_jsonl(log_path)
    lengths = [r["usage"]["output_tokens"] for r in records if r["finish_reason"] == "stop"]
    print(f"finished: {len(lengths)}/{len(records)}; still cut off: "
          f"{sum(r['finish_reason'] == 'length' for r in records)}")
    if lengths:
        print(f"output tokens of finished replies: median {statistics.median(lengths):.0f}, "
              f"longest {max(lengths)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("rerun-truncated",))
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--submit", action="store_true", help="spend real money")
    args = parser.parse_args()
    try:
        rerun_truncated(paths(args.mock), args.model, args.max_tokens, args.mock, args.submit)
    except (PlanError, BudgetExceeded, NeedsReconciliation, InvalidRequest) as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
