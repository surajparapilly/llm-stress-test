"""Run a list of calls through a batch client: budget-checked, logged and resumable.

Crash safety comes from write order. An "intent" is stored before a batch is created and a
"submitted" event right after. If a crash leaves an intent with no batch ID, nothing further is
submitted until a person says whether that batch exists, so no call is ever paid for twice.
"""

import json
import secrets
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from clients.base import BatchClient, LLMRequest, SubmissionRejected
from common import append_jsonl, read_jsonl, write_jsonl
from costs import check_budget, committed_spend, cost_usd, open_batches


class NeedsReconciliation(Exception):
    pass


class InvalidRequest(Exception):
    pass


@dataclass
class Call:
    call_id: str
    request: LLMRequest
    record: dict  # metadata copied into the log record
    price: dict


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def new_id(prefix: str) -> str:
    return f"{prefix}-{datetime.now(UTC):%Y%m%dT%H%M%S}-{secrets.token_hex(3)}"


class Executor:
    def __init__(self, client: BatchClient, raw_dir: Path, config: dict, echo=print,
                 sleep=time.sleep):
        self.client = client
        self.raw_dir = Path(raw_dir)
        self.ledger = self.raw_dir / "batches.jsonl"
        self.pending_dir = self.raw_dir / "pending"
        self.budget = config["budget"]
        self.max_retries = config["runner"]["max_retries"]
        self.poll_seconds = config["runner"]["poll_seconds"]
        self.echo = echo
        self.sleep = sleep
        self.run_id = new_id("run")
        self._token_counts: dict[str, int] = {}

    # -- state -------------------------------------------------------------------------------
    def done(self, log_path: Path) -> set[str]:
        return {r["call_id"] for r in read_jsonl(log_path)}

    def failures(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for event in read_jsonl(self.ledger):
            if event["event"] == "failure":
                counts[event["call_id"]] = counts.get(event["call_id"], 0) + 1
        return counts

    def spent(self) -> float:
        return committed_spend(self.raw_dir, self.ledger)

    # -- projection --------------------------------------------------------------------------
    def project(self, calls: list[Call]) -> tuple[float, list[int]]:
        """Worst-case cost: counted input tokens plus max_tokens of output for every call."""
        missing = [c for c in calls if c.call_id not in self._token_counts]
        if missing:
            counts = self.client.count_tokens([c.request for c in missing])
            self._token_counts.update(
                (c.call_id, n) for c, n in zip(missing, counts, strict=True))
        counts = [self._token_counts[c.call_id] for c in calls]
        total = sum(cost_usd(c.price, n, c.request.max_tokens)
                    for c, n in zip(calls, counts, strict=True))
        return total, counts

    def headroom(self) -> float:
        limit = min(self.budget["stop_at_usd"], self.budget["budget_usd"])
        return limit - self.spent()

    def next_batch(self, calls: list[Call]) -> list[Call]:
        """The longest prefix of calls whose worst case fits the remaining budget.

        Taking a prefix keeps the seeded random order, so every batch is a random mix of cells.
        """
        _, counts = self.project(calls)
        room, total, size = self.headroom(), 0.0, 0
        for call, count in zip(calls, counts, strict=True):
            total += cost_usd(call.price, count, call.request.max_tokens)
            if total > room:
                break
            size += 1
        return calls[:size]

    # -- execution ---------------------------------------------------------------------------
    def collect_open(self) -> None:
        """Finish any batch left over from an earlier, interrupted run."""
        for batch in open_batches(self.ledger):
            if "batch_id" not in batch:
                raise NeedsReconciliation(
                    f"intent {batch['intent_id']} ({batch['n_calls']} calls, created "
                    f"{batch['timestamp_utc']}) has no batch ID. Look in the provider console. "
                    f"If the batch exists, run: runner adopt {batch['intent_id']} <batch_id>. "
                    f"If it does not, run: runner discard {batch['intent_id']}.")
            self._collect(batch["intent_id"], batch["batch_id"])

    def run(self, calls: list[Call], log_path: Path, max_calls: int | None = None) -> int:
        """Run every call not yet logged. Returns the number of records now missing.

        Calls are split into batches that each fit the remaining budget in the worst case.
        Actual costs free up room for the next batch. BudgetExceeded is raised when not even
        one more call fits.
        """
        self.collect_open()
        submitted = 0
        while True:
            done = self.done(log_path)
            pending = [c for c in calls if c.call_id not in done]
            if max_calls is not None:
                pending = pending[: max(0, max_calls - submitted)]
            if not pending:
                done = self.done(log_path)
                return sum(c.call_id not in done for c in calls)
            batch = self.next_batch(pending)
            if len(batch) < len(pending):
                self.echo(f"budget split: sending {len(batch)} of {len(pending)} pending calls "
                          f"(room for ${self.headroom():.4f} worst case)")
            self._submit(batch or pending[:1], log_path)  # an empty batch raises below
            submitted += len(batch)
            self.collect_open()

    def _submit(self, calls: list[Call], log_path: Path) -> None:
        projected, counts = self.project(calls)
        spent = self.spent()
        check_budget(spent, projected, self.budget)  # the last line of defence
        intent = new_id("intent")
        pending_path = self.pending_dir / f"{intent}.jsonl"
        failures = self.failures()
        write_jsonl(pending_path, [
            {**c.record, "call_id": c.call_id, "run_id": self.run_id,
             "prompt_tokens_est": n, "price_per_mtok": c.price,
             "retries": failures.get(c.call_id, 0)}
            for c, n in zip(calls, counts, strict=True)])
        append_jsonl(self.ledger, [{
            "event": "intent", "intent_id": intent, "timestamp_utc": now(),
            "run_id": self.run_id, "n_calls": len(calls), "reserved_usd": projected,
            "log_path": str(log_path.relative_to(self.raw_dir))}])
        try:
            batch_id = self.client.submit([(c.call_id, c.request) for c in calls])
        except SubmissionRejected:
            append_jsonl(self.ledger, [{"event": "discarded", "intent_id": intent,
                                        "timestamp_utc": now()}])
            pending_path.unlink()
            raise
        append_jsonl(self.ledger, [{"event": "submitted", "intent_id": intent,
                                    "batch_id": batch_id, "timestamp_utc": now()}])
        self.echo(f"submitted {batch_id}: {len(calls)} calls, worst case ${projected:.4f}, "
                  f"committed before this batch ${spent:.4f}")

    def _collect(self, intent: str, batch_id: str) -> None:
        events = read_jsonl(self.ledger)
        header = next(e for e in events if e["event"] == "intent" and e["intent_id"] == intent)
        log_path = self.raw_dir / header["log_path"]
        pending_path = self.pending_dir / f"{intent}.jsonl"
        meta = {r["call_id"]: r for r in read_jsonl(pending_path)}
        while not self.client.is_finished(batch_id):
            self.echo(f"waiting for {batch_id}")
            self.sleep(self.poll_seconds)
        done, failures, invalid = self.done(log_path), self.failures(), []
        records, failure_events = [], []
        for result in self.client.results(batch_id):
            base = meta.get(result.custom_id)
            if base is None or result.custom_id in done:
                continue
            record = {k: v for k, v in base.items() if k != "price_per_mtok"}
            record.update(batch_id=batch_id, timestamp_utc=now(), latency_ms=None)
            if result.response is not None:
                r = result.response
                record.update(
                    model_returned=r.model_returned, response_text=r.text,
                    finish_reason=r.finish_reason, stop_reason_raw=r.stop_reason_raw,
                    stop_category=r.stop_category, error=None,
                    usage={"input_tokens": r.input_tokens, "output_tokens": r.output_tokens,
                           "reasoning_tokens": r.reasoning_tokens},
                    cost_usd=cost_usd(base["price_per_mtok"], r.input_tokens, r.output_tokens))
                records.append(record)
                continue
            failure_events.append({"event": "failure", "call_id": result.custom_id,
                                   "batch_id": batch_id, "error": result.error,
                                   "timestamp_utc": now()})
            if not result.retryable:
                invalid.append(f"{result.custom_id}: {result.error}")
            elif failures.get(result.custom_id, 0) >= self.max_retries:
                record.update(model_returned=None, response_text=None, finish_reason=None,
                              usage=None, error=result.error, cost_usd=0.0)
                records.append(record)
        append_jsonl(log_path, records)
        if failure_events:
            append_jsonl(self.ledger, failure_events)
        append_jsonl(self.ledger, [{"event": "collected", "intent_id": intent,
                                    "batch_id": batch_id, "timestamp_utc": now()}])
        pending_path.unlink(missing_ok=True)
        cost = sum(r["cost_usd"] for r in records)
        self.echo(f"collected {batch_id}: {len(records)} logged, {len(failure_events)} failed, "
                  f"cost ${cost:.4f}, committed total ${self.spent():.4f}")
        if invalid:
            raise InvalidRequest("the provider rejected requests as invalid; fix the code "
                                 "before retrying:\n" + json.dumps(invalid[:5], indent=2))

    # -- manual reconciliation ---------------------------------------------------------------
    def adopt(self, intent: str, batch_id: str) -> None:
        append_jsonl(self.ledger, [{"event": "submitted", "intent_id": intent,
                                    "batch_id": batch_id, "timestamp_utc": now()}])

    def discard(self, intent: str) -> None:
        append_jsonl(self.ledger, [{"event": "discarded", "intent_id": intent,
                                    "timestamp_utc": now()}])
        (self.pending_dir / f"{intent}.jsonl").unlink(missing_ok=True)
