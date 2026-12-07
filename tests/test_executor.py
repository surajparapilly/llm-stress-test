import pytest

import probes
import runner
from clients.base import SubmissionRejected
from clients.mock import MockClient
from common import experiment_config, read_jsonl
from costs import BudgetExceeded, open_batches
from executor import Executor, NeedsReconciliation


@pytest.fixture(scope="session")
def item_index(items):
    return {i["item_id"]: i for group in items.values() for i in group}


@pytest.fixture
def calls():
    return runner.plan("pilot2", "haiku", ["C0"])[:40]


def build(tmp_path, items, fail_rate=0.0, client=None, **budget):
    config = experiment_config()
    config["runner"]["poll_seconds"] = 0
    config["budget"].update(budget)
    client = client or MockClient(tmp_path / "mock", items, fail_rate)
    return Executor(client, tmp_path / "raw", config, echo=lambda *_: None)


def test_plan_is_shuffled_deterministically():
    first = runner.plan("pilot2", "haiku", ["C0", "C1", "C2"])
    second = runner.plan("pilot2", "haiku", ["C0", "C1", "C2"])
    ids = [c.call_id for c in first]
    assert ids == [c.call_id for c in second]
    assert len(ids) == len(set(ids)) == 120 * 12
    assert ids != sorted(ids)
    assert all(len(i) <= 64 for i in ids)


def test_log_reads_do_not_grow_with_the_number_of_calls(tmp_path, item_index, monkeypatch):
    many = runner.plan("pilot2", "haiku", ["C0"])
    reads = []
    for size in (10, 200):
        executor = build(tmp_path / str(size), item_index)
        original, count = executor.done, []
        monkeypatch.setattr(executor, "done",
                            lambda path, f=original, c=count: c.append(1) or f(path))
        executor.run(many[:size], tmp_path / str(size) / "raw" / "pilot" / "calls_haiku.jsonl")
        reads.append(len(count))
    assert reads[0] == reads[1]


def test_logs_every_call_once_and_resume_adds_nothing(tmp_path, item_index, calls):
    log = tmp_path / "raw" / "pilot" / "calls_haiku.jsonl"
    assert build(tmp_path, item_index).run(calls, log) == 0
    assert build(tmp_path, item_index).run(calls, log) == 0
    records = read_jsonl(log)
    assert sorted(r["call_id"] for r in records) == sorted(c.call_id for c in calls)
    assert all(r["cost_usd"] >= 0 and r["user_prompt"] and r["usage"] for r in records)
    assert len(list((tmp_path / "mock").glob("*.json"))) == 1


def test_failed_calls_are_retried(tmp_path, item_index, calls):
    log = tmp_path / "raw" / "pilot" / "calls_haiku.jsonl"
    build(tmp_path, item_index, fail_rate=0.3).run(calls, log)
    records = read_jsonl(log)
    assert len({r["call_id"] for r in records}) == len(records) == len(calls)
    assert any(r["retries"] > 0 for r in records)


def test_permanent_failure_is_logged_after_max_retries(tmp_path, item_index, calls):
    log = tmp_path / "raw" / "pilot" / "calls_haiku.jsonl"
    executor = build(tmp_path, item_index, fail_rate=1.0)
    executor.run(calls[:3], log)
    records = read_jsonl(log)
    assert [r["retries"] for r in records] == [executor.max_retries] * 3
    assert all(r["error"] and r["cost_usd"] == 0 for r in records)


def test_crash_after_submit_collects_without_resubmitting(tmp_path, item_index, calls):
    log = tmp_path / "raw" / "pilot" / "calls_haiku.jsonl"

    class Crashes(MockClient):
        def results(self, batch_id):
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        build(tmp_path, item_index, client=Crashes(tmp_path / "mock", item_index)).run(calls, log)
    assert read_jsonl(log) == []
    resumed = build(tmp_path, item_index)
    assert resumed.spent() > 0, "an unfinished batch must stay reserved"
    assert resumed.run(calls, log) == 0
    assert len(read_jsonl(log)) == len(calls)
    assert len(list((tmp_path / "mock").glob("*.json"))) == 1


def test_unknown_submit_outcome_blocks_until_reconciled(tmp_path, item_index, calls):
    log = tmp_path / "raw" / "pilot" / "calls_haiku.jsonl"

    class TimesOut(MockClient):
        def submit(self, requests):
            raise TimeoutError

    with pytest.raises(TimeoutError):
        build(tmp_path, item_index, client=TimesOut(tmp_path / "mock", item_index)).run(calls, log)
    executor = build(tmp_path, item_index)
    with pytest.raises(NeedsReconciliation):
        executor.run(calls, log)
    executor.discard(open_batches(executor.ledger)[0]["intent_id"])
    assert executor.run(calls, log) == 0


def test_rejected_submission_reserves_nothing(tmp_path, item_index, calls):
    class Rejects(MockClient):
        def submit(self, requests):
            raise SubmissionRejected("400")

    executor = build(tmp_path, item_index, client=Rejects(tmp_path / "mock", item_index))
    with pytest.raises(SubmissionRejected):
        executor.run(calls, tmp_path / "raw" / "pilot" / "calls_haiku.jsonl")
    assert executor.spent() == 0


def test_refuses_batch_that_could_pass_stop_line(tmp_path, item_index, calls):
    log = tmp_path / "raw" / "pilot" / "calls_haiku.jsonl"
    executor = build(tmp_path, item_index, stop_at_usd=0.0001)
    with pytest.raises(BudgetExceeded):
        executor.run(calls, log)
    assert not (tmp_path / "mock").exists(), "nothing may be submitted"
    assert read_jsonl(log) == []


def worst_case(executor, calls):
    return executor.project(calls)[0]


def test_splits_into_batches_that_each_fit_in_the_worst_case(tmp_path, item_index, calls):
    probe = build(tmp_path / "probe", item_index)
    limit = worst_case(probe, calls[:15])  # room for about 15 of 40 calls at a time
    executor = build(tmp_path, item_index, stop_at_usd=limit)
    log = tmp_path / "raw" / "pilot" / "calls_haiku.jsonl"
    assert executor.run(calls, log) == 0
    events = read_jsonl(executor.ledger)
    intents = [e for e in events if e["event"] == "intent"]
    assert len(intents) > 1
    cost_of = {r["call_id"]: r["cost_usd"] for r in read_jsonl(log)}
    batch_ids = [e["batch_id"] for e in events if e["event"] == "submitted"]
    spent = 0.0
    for intent, batch_id in zip(intents, batch_ids, strict=True):
        assert spent + intent["reserved_usd"] <= limit + 1e-12
        spent += sum(cost_of[r["call_id"]] for r in read_jsonl(log) if r["batch_id"] == batch_id)
    # Batches follow the seeded order.
    first = [r for r in read_jsonl(log) if r["batch_id"] == batch_ids[0]]
    assert {r["call_id"] for r in first} == {c.call_id for c in calls[: len(first)]}


def test_stops_partway_without_ever_passing_the_limit(tmp_path, item_index, calls):
    probe = build(tmp_path / "probe", item_index)
    limit = worst_case(probe, calls[:3])
    executor = build(tmp_path, item_index, stop_at_usd=limit)
    log = tmp_path / "raw" / "pilot" / "calls_haiku.jsonl"
    with pytest.raises(BudgetExceeded):
        executor.run(calls, log)
    assert 0 < len(read_jsonl(log)) < len(calls)
    assert executor.spent() <= limit


def test_sweep_sends_each_item_once_in_the_neutral_cell(tmp_path, item_index):
    calls = probes.sweep_calls("haiku")
    assert len(calls) == 130
    assert {(c.record["framing"], c.record["constraint"]) for c in calls} == {("F0", "C0")}
    log = tmp_path / "raw" / "sweep" / "calls_haiku.jsonl"
    assert build(tmp_path, item_index).run(calls, log) == 0
    rows = probes.summarise_sweep(read_jsonl(log), item_index)
    assert [(r["task"], r["level"], r["n"]) for r in rows] == [
        (t, level, 10) for t, top in (("T1", 5), ("T2", 8)) for level in range(1, top + 1)]


def test_t3_sweep_uses_only_the_new_levels():
    calls = probes.sweep_calls("haiku", ("T3",))
    assert sorted({c.record["difficulty"] for c in calls}) == [3, 4, 5, 6]
    assert len(calls) == 40


def test_projection_is_worst_case(tmp_path, item_index, calls):
    executor = build(tmp_path, item_index)
    projected, counts = executor.project(calls)
    limit = experiment_config()["constraints"]["default_max_tokens"]
    expected = sum((n * 0.05 + limit * 0.25) / 1e6 for n in counts)
    assert projected == pytest.approx(expected)


def test_real_gates_block_unapproved_runs(tmp_path, monkeypatch):
    where = runner.Paths(tmp_path)
    with pytest.raises(runner.PlanError, match="blocked"):
        runner.check_gates("main", "opus", ["C0"], where, mock=False)
    with pytest.raises(runner.PlanError, match="finish the haiku main run"):
        runner.check_gates("main", "opus", ["C0"], where, mock=True)
    monkeypatch.setattr(runner, "frozen_tag_exists", lambda: False)
    with pytest.raises(runner.PlanError, match="v1-frozen"):
        runner.check_gates("main", "haiku", ["C0", "C1", "C2"], where, mock=False)
    runner.check_gates("pilot2", "haiku", ["C0", "C1", "C2"], where, mock=False)
