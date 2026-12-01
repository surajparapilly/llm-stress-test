import pytest

from calibrate import caps_from, percentile
from score import parse_answer, parse_confidence, score_record, table_row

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


def test_nearest_rank_percentile():
    assert percentile([10, 20, 30, 40], 25) == 10
    assert percentile(list(range(1, 101)), 25) == 25


def test_caps_use_c0_only_and_words_use_visible_tokens():
    records = [{"task": t, "constraint": c, "error": None, "finish_reason": "stop",
                "usage": {"output_tokens": n, "reasoning_tokens": 50}}
               for t in ("T1", "T2", "T3", "T4")
               for c, n in (("C0", 150), ("C0", 250), ("C2", 5))]
    cap = caps_from(records)["T1"]
    assert (cap["max_tokens"], cap["words"], cap["n_c0"]) == (150, 60, 2)
