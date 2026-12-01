"""Plan and run the experiment.

Nothing is sent to a paid API unless --submit is given; without it the command only prints the
cost projection (token counting is free). --mock runs everything offline into results/mock/.

  runner run pilot haiku --constraints C0 C2 [--submit | --mock]
  runner status
"""

import argparse
import random
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from clients.base import LLMRequest
from common import (
    CONSTRAINTS,
    FRAMINGS,
    ITEMS_DIR,
    ROOT,
    TASKS,
    experiment_config,
    load_yaml,
    models_config,
    read_jsonl,
)
from costs import BudgetExceeded, logged_spend
from executor import Call, Executor, InvalidRequest, NeedsReconciliation
from prompts.build import paraphrase_assignment, render

PHASES = ("pilot2", "main")
ITEM_FOLDERS = ("pilot", "pilot2", "sweep", "v1")
FREEZE_TAG = "v1-frozen"


class PlanError(Exception):
    pass


@dataclass(frozen=True)
class Paths:
    results: Path
    caps: Path

    @property
    def raw(self) -> Path:
        return self.results / "raw"

    def log(self, phase: str, model_key: str) -> Path:
        return self.raw / phase / f"calls_{model_key}.jsonl"


def paths(mock: bool) -> Paths:
    if mock:
        return Paths(ROOT / "results" / "mock", ROOT / "results" / "mock" / "caps.yaml")
    return Paths(ROOT / "results", ROOT / "config" / "caps.yaml")


def load_items(phase: str, model: dict) -> list[dict]:
    folder = ITEMS_DIR / ("pilot" if phase == "pilot" else experiment_config()["items"]["version"])
    items = [item for task in TASKS for item in read_jsonl(folder / f"{task}.jsonl")]
    if phase == "main" and model["role"] == "preview":
        items = [i for i in items if i["preview"]]
    return items


def make_request(model: dict, constraint: str, prompt: dict) -> LLMRequest:
    return LLMRequest(
        model=model["id"], system=prompt["system_prompt"], user=prompt["user_prompt"],
        max_tokens=prompt["max_tokens"], thinking=model.get("thinking"),
        effort=(model.get("effort") or {}).get(constraint))


def plan(phase: str, model_key: str, constraints: list[str], caps_path: Path) -> list[Call]:
    """Every (item, cell) call for one model, in a logged, seeded random order."""
    model = models_config()[model_key]
    items = load_items(phase, model)
    paraphrases = paraphrase_assignment(items)
    caps = load_yaml(caps_path).get(model_key, {}) if caps_path.exists() else {}
    if "C1" in constraints and set(caps) < set(TASKS):
        raise PlanError(f"no C1 caps for {model_key} in {caps_path}; run calibrate first")
    seed = experiment_config()["seeds"]["order"]
    cells = [(item, f, c) for item in sorted(items, key=lambda i: i["item_id"])
             for f in FRAMINGS for c in CONSTRAINTS]
    random.Random(f"{seed}:{phase}:{model_key}").shuffle(cells)
    calls = []
    for order, (item, framing, constraint) in enumerate(cells):
        if constraint not in constraints:
            continue
        cap = caps[item["task"]] if constraint == "C1" else {}
        prompt = render(item, framing, constraint, paraphrases[item["item_id"]],
                        cap.get("max_tokens"), cap.get("words"))
        request = make_request(model, constraint, prompt)
        record = {
            "phase": phase, "model_key": model_key, "provider": model["provider"],
            "model_requested": model["id"], "task": item["task"], "item_id": item["item_id"],
            "item_hash": item["item_hash"], "difficulty": item["difficulty"],
            "framing": framing, "constraint": constraint,
            "frame_paraphrase_id": prompt["frame_paraphrase_id"],
            "system_prompt": prompt["system_prompt"], "user_prompt": prompt["user_prompt"],
            "order_seed": seed, "order_index": order,
            "params": {"temperature": model["temperature"], "max_tokens": request.max_tokens,
                       "thinking": request.thinking, "effort": request.effort},
            "parsed_answer": None, "parsed_confidence": None, "outcome": None, "correct": None,
        }
        call_id = f"{phase}-{model_key}-{item['item_id']}-{framing}-{constraint}"
        calls.append(Call(call_id, request, record, model["price_per_mtok"]))
    return calls


def completed(phase: str, model_key: str, constraints: list[str], where: Paths) -> bool:
    model = models_config()[model_key]
    expected = len(load_items(phase, model)) * len(FRAMINGS) * len(constraints)
    logged = [r for r in read_jsonl(where.log(phase, model_key)) if r["constraint"] in constraints]
    return len(logged) >= expected


def frozen_tag_exists() -> bool:
    out = subprocess.run(["git", "tag", "--list", FREEZE_TAG], cwd=ROOT, capture_output=True,
                         text=True, check=False)
    return out.stdout.strip() == FREEZE_TAG


def check_gates(phase: str, model_key: str, constraints: list[str], where: Paths,
                mock: bool) -> None:
    """Enforce the spending order in the spec. Mock runs skip the human decisions."""
    models = models_config()
    model = models[model_key]
    if not mock and model.get("blocked"):
        raise PlanError(f"{model_key} is blocked: {model['blocked']}")
    if model["role"] == "preview":
        if phase == "pilot":
            raise PlanError("the pilot runs on the main model only")
        main_key = next(k for k, m in models.items() if m["role"] == "main")
        if not completed("main", main_key, list(CONSTRAINTS), where):
            raise PlanError(f"finish the {main_key} main run before the preview model")
        if set(constraints) - {"C0"} and not completed("main", model_key, ["C0"], where):
            raise PlanError("run the preview model's C0 cells first")
    if phase == "main" and model["role"] == "main" and not mock:
        if set(constraints) != set(CONSTRAINTS):
            raise PlanError("the main run interleaves all constraints; do not split it")
        if not frozen_tag_exists():
            raise PlanError(f"the main run starts only after the repo is tagged {FREEZE_TAG}")


def make_client(model: dict, where: Paths, mock: bool):
    config = experiment_config()["runner"]
    if mock:
        from clients.mock import MockClient
        items = {i["item_id"]: i for folder in ITEM_FOLDERS for task in TASKS
                 for i in read_jsonl(ITEMS_DIR / folder / f"{task}.jsonl")}
        return MockClient(where.results / "mock_batches", items)
    from clients.registry import create
    return create(model["provider"], max_retries=config["max_retries"],
                  count_workers=config["count_tokens_workers"])


def make_executor(model_key: str, where: Paths, mock: bool) -> Executor:
    config = experiment_config()
    if mock:
        config["runner"]["poll_seconds"] = 0
    return Executor(make_client(models_config()[model_key], where, mock), where.raw, config)


def run_phase(phase: str, model_key: str, constraints: list[str], mock: bool, submit: bool,
              max_calls: int | None = None) -> None:
    where = paths(mock)
    check_gates(phase, model_key, constraints, where, mock)
    calls = plan(phase, model_key, constraints, where.caps)
    executor = make_executor(model_key, where, mock)
    log_path = where.log(phase, model_key)
    done = executor.done(log_path)
    pending = [c for c in calls if c.call_id not in done]
    if max_calls is not None:
        pending = pending[:max_calls]
    print(f"{phase}/{model_key} {' '.join(constraints)}: {len(calls)} planned, "
          f"{len(pending)} to send now")
    if not (mock or submit):
        print(describe_estimate(executor, pending))
        return
    missing = executor.run(calls, log_path, max_calls)
    print(f"done; {missing} planned calls not yet logged")


def describe_estimate(executor: Executor, pending: list[Call]) -> str:
    projected, _ = executor.project(pending) if pending else (0.0, [])
    spent = executor.spent()
    limit = experiment_config()["budget"]["stop_at_usd"]
    first = len(executor.next_batch(pending)) if pending else 0
    if not pending:
        verdict = "nothing to send"
    elif first == len(pending):
        verdict = "would send as one batch"
    elif first:
        verdict = (f"would split into several batches, the first with {first} calls; it stops "
                   "partway if actual costs leave no room")
    else:
        verdict = "would REFUSE: not even one call fits"
    return (f"committed ${spent:.4f} + worst case ${projected:.4f} = ${spent + projected:.4f} "
            f"(stop at ${limit:.2f}): {verdict}. Add --submit to send; this was a free estimate.")


def status(mock: bool) -> None:
    where = paths(mock)
    for path in sorted(where.raw.rglob("calls_*.jsonl")):
        records = read_jsonl(path)
        errors = sum(1 for r in records if r["error"])
        print(f"{path.relative_to(where.raw)}: {len(records)} logged, {errors} failed")
    print(f"spend from usage: ${logged_spend(where.raw):.4f}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mock", action="store_true", help="offline run into results/mock/")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("phase", choices=PHASES)
    run.add_argument("model")
    run.add_argument("--constraints", nargs="+", choices=CONSTRAINTS, default=list(CONSTRAINTS))
    run.add_argument("--submit", action="store_true", help="spend real money")
    run.add_argument("--max-calls", type=int)
    sub.add_parser("status")
    adopt = sub.add_parser("adopt")
    adopt.add_argument("intent")
    adopt.add_argument("batch_id")
    sub.add_parser("discard").add_argument("intent")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            run_phase(args.phase, args.model, args.constraints, args.mock, args.submit,
                      args.max_calls)
        elif args.command == "status":
            status(args.mock)
        else:
            where = paths(args.mock)
            executor = Executor(None, where.raw, experiment_config())
            if args.command == "adopt":
                executor.adopt(args.intent, args.batch_id)
            else:
                executor.discard(args.intent)
    except (PlanError, BudgetExceeded, NeedsReconciliation, InvalidRequest) as error:
        sys.exit(f"error: {error}")


if __name__ == "__main__":
    main()
