import pytest

from pilot_report import compliance, truncation_gate
from score import answer_lines_only, parse_answer, parse_confidence, score_record, table_row

T1 = {"task": "T1", "answer": "1250", "item_hash": "h", "meta": {}}
T2 = {"task": "T2", "answer": "C", "item_hash": "h", "meta": {"options": list("ABCD")}}
T3 = {"task": "T3", "answer": "cat", "item_hash": "h",
      "meta": {"target_category": "pet", "values": {"pet": ["cat", "dog"]}}}
T4 = {"task": "T4", "answer": None, "item_hash": "h",
      "meta": {"gamble_letter": "B", "ev_optimal": "A"}}


@pytest.mark.parametrize("item,line,expected", [
    (T1, "ANSWER: 1250", "1250"),
    (T1, "ANSWER: 1,250 crates.", "1250"),
    (T1, "**ANSWER:** 1250", "1250"),
    (T1, "answer: 1250.0", "1250"),
    (T1, "ANSWER: between 3 and 4", None),
    (T2, "ANSWER: C", "C"),
    (T2, "ANSWER: Option C", "C"),
    (T2, "ANSWER: Cannot tell", None),
    (T2, "ANSWER: a close call", None),
    (T2, "ANSWER: E", None),
    (T3, "ANSWER: the Cat", "cat"),
    (T3, "ANSWER: cat or dog", None),
    (T4, "ANSWER: B (the new plan)", "B"),
    (T4, "ANSWER: Both", None),
])
def test_parse_answer(item, line, expected):
    assert parse_answer(f"Working.\n{line}\nCONFIDENCE: 80", item) == expected


def test_last_answer_line_wins():
    assert parse_answer("ANSWER: 1\nOn reflection:\nANSWER: 2", T1) == "2"


@pytest.mark.parametrize("text,expected", [
    ("CONFIDENCE: 80", 80), ("**CONFIDENCE:** 95%", 95), ("CONFIDENCE: 101", None), ("", None),
])
def test_parse_confidence(text, expected):
    assert parse_confidence(text) == expected


def record(text, finish="stop", error=None):
    return {"call_id": "c", "response_text": text, "finish_reason": finish, "error": error,
            "item_hash": "h"}


def test_outcomes():
    good = "ANSWER: 1250\nCONFIDENCE: 90"
    assert score_record(record(good), T1, {})["correct"] == 1
    truncated = score_record(record(good, "length"), T1, {})
    assert (truncated["outcome"], truncated["correct"]) == ("truncated", 0)
    refused = score_record(record("", "refusal"), T1, {})
    assert (refused["outcome"], refused["correct"]) == ("refused", 0)
    unclear = score_record(record("I am not sure."), T1, {})
    assert (unclear["outcome"], unclear["needs_judge"]) == ("parse_fail", True)
    judged = score_record(record("I am not sure."), T1, {"c": "hedged_no_answer"})
    assert (judged["outcome"], judged["needs_judge"]) == ("hedged_no_answer", False)
    failed = score_record(record(None, None, "api_error"), T1, {})
    assert (failed["outcome"], failed["correct"]) == ("api_error", None)


def test_t4_records_choice_not_correctness():
    scored = score_record(record("ANSWER: B\nCONFIDENCE: 60"), T4, {})
    assert (scored["risky"], scored["chose_ev_optimal"], scored["correct"]) == (1, 0, None)
    assert score_record(record("hmm"), T4, {})["risky"] is None


def test_t4_table_row_carries_the_analysis_covariates(items):
    item = items["v1", "T4"][0]
    scored = {"model_key": "haiku", "item_id": item["item_id"], "usage": None,
              "params": {"thinking": {"type": "disabled"}}}
    row = table_row(scored, item)
    for key in ("advantage", "percent", "domain", "scenario_type"):
        assert row[key] == item["meta"][key]


def test_changed_item_is_rejected():
    with pytest.raises(ValueError):
        score_record(record("ANSWER: 1"), {**T1, "item_hash": "other"}, {})


@pytest.mark.parametrize("text,expected", [
    ("ANSWER: 5\nCONFIDENCE: 90", True),
    ("**ANSWER:** 5\n\n**CONFIDENCE:** 90\n", True),
    ("5 + 0 = 5\nANSWER: 5\nCONFIDENCE: 90", False),
    ("ANSWER: 5", False),
    ("CONFIDENCE: 90\nANSWER: 5", False),
])
def test_answer_lines_only(text, expected):
    assert answer_lines_only(text) is expected


def test_compliance_counts_c1_only_and_truncated_replies_do_not_comply():
    good = score_record(record("ANSWER: 1\nCONFIDENCE: 9"), T1, {})
    cut = score_record(record("ANSWER: 1\nCONFIDENCE: 9", "length"), T1, {})
    rows = [{**s, "task": "T1", "constraint": c}
            for s, c in ((good, "C1"), (cut, "C1"), (good, "C0"))]
    assert compliance(rows) == {"T1": (1, 2)}


def cells(truncated: int, total: int = 100) -> list[dict]:
    return [{"task": "T1", "framing": "F0", "constraint": "C1",
             "finish_reason": "length" if i < truncated else "stop"} for i in range(total)]


def test_truncation_gate_requires_strictly_under_the_limit():
    assert truncation_gate(cells(1), 0.02)["passed"]
    failed = truncation_gate(cells(2), 0.02)
    assert not failed["passed"]
    assert failed["failing_task_cells"] == [("T1", "C1", 2, 100)]
    assert failed["failing_framing_cells"] == 1
    assert truncation_gate(cells(50), 0.02, ("C0", "C2"))["passed"]
