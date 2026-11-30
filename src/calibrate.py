"""Set C1 output caps: the 25th percentile of each model's C0 output length on each task.

Haiku is calibrated from its pilot; the preview model from its own main-run C0 cells.
"""

import argparse
import math

import yaml

from common import TASKS, experiment_config, load_yaml, models_config, read_jsonl
from prompts.build import word_limit
from runner import PlanError, frozen_tag_exists, paths


def percentile(values: list[int], percent: float) -> int:
    """Nearest-rank percentile."""
    ordered = sorted(values)
    return ordered[max(1, math.ceil(percent / 100 * len(ordered))) - 1]


def caps_from(records: list[dict]) -> dict:
    percent = experiment_config()["constraints"]["c1_cap_percentile"]
    caps = {}
    for task in TASKS:
        usable = [r for r in records
                  if r["task"] == task and r["constraint"] == "C0" and not r["error"]
                  and r["finish_reason"] in ("stop", "length")]
        if not usable:
            raise PlanError(f"no usable C0 records for {task}")
        totals = [r["usage"]["output_tokens"] for r in usable]
        visible = [r["usage"]["output_tokens"] - (r["usage"]["reasoning_tokens"] or 0)
                   for r in usable]
        # The cap covers all output tokens; the word limit is about the visible reply only.
        caps[task] = {"max_tokens": percentile(totals, percent),
                      "words": word_limit(percentile(visible, percent)),
                      "n_c0": len(usable)}
    return caps


def calibrate(model_key: str, mock: bool) -> dict:
    where = paths(mock)
    model = models_config()[model_key]
    phase = "pilot" if model["role"] == "main" else "main"
    if not mock and model["role"] == "main" and frozen_tag_exists():
        raise PlanError("caps are frozen at v1-frozen and cannot be recalibrated")
    caps = caps_from(read_jsonl(where.log(phase, model_key)))
    everything = load_yaml(where.caps) if where.caps.exists() else {}
    everything[model_key] = caps
    where.caps.parent.mkdir(parents=True, exist_ok=True)
    where.caps.write_text("# Written by src/calibrate.py. Do not edit by hand.\n"
                          + yaml.safe_dump(everything, sort_keys=True))
    return caps


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()
    for task, cap in calibrate(args.model, args.mock).items():
        print(f"{task}: max_tokens={cap['max_tokens']} words={cap['words']} (n={cap['n_c0']})")


if __name__ == "__main__":
    main()
