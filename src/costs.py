"""Cost accounting. Spend comes from response usage; unfinished batches are reserved in full."""

from pathlib import Path

from common import read_jsonl


class BudgetExceeded(Exception):
    pass


def cost_usd(price_per_mtok: dict, input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * price_per_mtok["input"]
            + output_tokens * price_per_mtok["output"]) / 1_000_000


def open_batches(ledger_path: Path) -> list[dict]:
    """Batches that may have been billed but whose results are not logged yet."""
    state: dict[str, dict] = {}
    for event in read_jsonl(ledger_path):
        kind, intent = event["event"], event.get("intent_id")
        if kind == "intent":
            state[intent] = dict(event)
        elif kind == "submitted":
            state[intent]["batch_id"] = event["batch_id"]
        elif kind in ("collected", "discarded"):
            state.pop(intent, None)
    return list(state.values())


def logged_spend(raw_dir: Path) -> float:
    """Total cost of every logged call, across all phases."""
    return sum(record.get("cost_usd") or 0.0
               for path in sorted(raw_dir.rglob("calls_*.jsonl"))
               for record in read_jsonl(path))


def committed_spend(raw_dir: Path, ledger_path: Path) -> float:
    return logged_spend(raw_dir) + sum(b["reserved_usd"] for b in open_batches(ledger_path))


def check_budget(spent: float, projected: float, budget: dict) -> None:
    limit = min(budget["stop_at_usd"], budget["budget_usd"])
    if spent + projected > limit:
        raise BudgetExceeded(
            f"refusing to submit: spent ${spent:.4f} + worst case ${projected:.4f} "
            f"= ${spent + projected:.4f}, over the ${limit:.2f} stop line")
