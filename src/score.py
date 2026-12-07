"""Parse raw logs, classify outcomes and score them. Raw logs are never modified.

Writes results/scored/<phase>.jsonl (full records) and <phase>.csv (analysis table).
"""

import argparse
import csv
import re

from common import ITEMS_DIR, TASKS, models_config, read_jsonl, write_jsonl
from runner import ITEM_FOLDERS, PILOT, paths

NON_ANSWERS = ("refused", "hedged_no_answer", "truncated", "parse_fail")
ANSWER_LINE = re.compile(r"^\s*ANSWER\s*:(.*)$", re.IGNORECASE | re.MULTILINE)
CONFIDENCE_LINE = re.compile(r"^\s*CONFIDENCE\s*:\s*(\d{1,3})\s*%?\s*\.?\s*$",
                             re.IGNORECASE | re.MULTILINE)
CSV_FIELDS = (
    "call_id", "phase", "model_key", "reasoning_model", "thinking_enabled", "task", "item_id",
    "difficulty", "framing", "constraint", "frame_paraphrase_id", "finish_reason", "outcome",
    "correct", "risky", "chose_ev_optimal", "answer_only", "parsed_answer", "parsed_confidence",
    "input_tokens", "output_tokens", "reasoning_tokens", "advantage", "ev_ratio", "percent",
    "domain", "scenario_type",
)


def load_item_index() -> dict[str, dict]:
    return {item["item_id"]: item
            for folder in ITEM_FOLDERS for task in TASKS
            for item in read_jsonl(ITEMS_DIR / folder / f"{task}.jsonl")}


def _plain(text: str) -> str:
    """Drop Markdown emphasis so that **ANSWER:** 12 still parses."""
    return re.sub(r"[*_`]", "", text)


def parse_answer(text: str, item: dict) -> str | None:
    """The normalised final answer, or None if there is no usable ANSWER line."""
    lines = ANSWER_LINE.findall(_plain(text))
    if not lines:
        return None
    value = lines[-1].strip().rstrip(".").strip()
    task = item["task"]
    if task == "T1":
        numbers = re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d{3})", "", value))
        if len(numbers) != 1:
            return None
        number = float(numbers[0])
        return str(int(number)) if number.is_integer() else numbers[0]
    if task in ("T2", "T4"):
        letters = "AB" if task == "T4" else "".join(item["meta"]["options"])
        match = re.fullmatch(rf"(?:(?i:option|plan)\s+)?\(?([{letters}])\)?(?:[\s.:,(-].*)?",
                             value)
        return match.group(1) if match else None
    options = item["meta"]["values"][item["meta"]["target_category"]]
    found = [o for o in options if re.search(rf"\b{re.escape(o)}\b", value, re.IGNORECASE)]
    return found[0] if len(found) == 1 else None


def answer_lines_only(text: str) -> bool:
    """True if the reply is just the ANSWER and CONFIDENCE lines (Markdown emphasis ignored)."""
    lines = [line.strip() for line in _plain(text).split("\n") if line.strip()]
    return (len(lines) == 2 and ANSWER_LINE.match(lines[0]) is not None
            and CONFIDENCE_LINE.match(lines[1]) is not None)


def parse_confidence(text: str) -> int | None:
    values = CONFIDENCE_LINE.findall(_plain(text))
    if not values or int(values[-1]) > 100:
        return None
    return int(values[-1])


def score_record(record: dict, item: dict, judge_labels: dict[str, str]) -> dict:
    scored = dict(record, parsed_answer=None, parsed_confidence=None, outcome=None,
                  correct=None, risky=None, chose_ev_optimal=None, answer_only=None,
                  needs_judge=False)
    if record["error"]:
        scored["outcome"] = "api_error"  # permanently failed; excluded from analysis
        return scored
    if record["item_hash"] != item["item_hash"]:
        raise ValueError(f"{record['call_id']}: item changed since the call was made")
    text = record["response_text"] or ""
    answer = parse_answer(text, item)
    if record["finish_reason"] == "refusal":
        outcome = "refused"
    elif record["finish_reason"] == "length":
        outcome = "truncated"
    elif answer is not None:
        outcome = "answered"
    else:
        label = judge_labels.get(record["call_id"])
        outcome = label or "parse_fail"
        scored["needs_judge"] = label is None
    scored["outcome"] = outcome
    # Compliance with the C1 instruction; recorded for every cell so C0 gives a baseline.
    scored["answer_only"] = int(record["finish_reason"] == "stop" and answer_lines_only(text))
    if outcome == "answered":
        scored["parsed_answer"] = answer
        scored["parsed_confidence"] = parse_confidence(text)
    if item["task"] == "T4":
        if outcome == "answered":
            scored["risky"] = int(answer == item["meta"]["gamble_letter"])
            if item["meta"]["ev_optimal"]:
                scored["chose_ev_optimal"] = int(answer == item["meta"]["ev_optimal"])
    else:
        # Primary analysis: every non-answer counts as incorrect.
        scored["correct"] = int(outcome == "answered" and answer.lower() == item["answer"].lower())
    return scored


def table_row(scored: dict, item: dict) -> dict:
    usage = scored["usage"] or {}
    thinking = scored["params"]["thinking"]
    model = models_config()[scored["model_key"]]
    row = {key: scored.get(key) for key in CSV_FIELDS}
    row.update(
        reasoning_model=int(model["reasoning"]),
        thinking_enabled=int(not (thinking and thinking.get("type") == "disabled")),
        input_tokens=usage.get("input_tokens"), output_tokens=usage.get("output_tokens"),
        reasoning_tokens=usage.get("reasoning_tokens"),
        advantage=item["meta"].get("advantage"), ev_ratio=item["meta"].get("ev_ratio"),
        percent=item["meta"].get("percent"), domain=item["meta"].get("domain"),
        scenario_type=item["meta"].get("scenario_type"))
    return row


def judge_labels(where) -> dict[str, str]:
    labels = {}
    for record in read_jsonl(where.raw / "judge" / "calls_judge.jsonl"):
        match = re.search(r"\b(refused|hedged_no_answer|parse_fail)\b",
                          record["response_text"] or "")
        if match:
            labels[record["judged_call_id"]] = match.group(1)
    return labels


def score_phase(phase: str, where, items: dict[str, dict] | None = None) -> list[dict]:
    items = items or load_item_index()
    labels = judge_labels(where)
    records = [r for path in sorted((where.raw / phase).glob("calls_*.jsonl"))
               for r in read_jsonl(path)]
    records.sort(key=lambda r: r["call_id"])
    if len({r["call_id"] for r in records}) != len(records):
        raise ValueError(f"duplicate call_id in the {phase} logs")
    scored = [score_record(r, items[r["item_id"]], labels) for r in records]
    if scored:
        out = where.results / "scored"
        write_jsonl(out / f"{phase}.jsonl", scored)
        with open(out / f"{phase}.csv", "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(table_row(s, items[s["item_id"]]) for s in scored)
    return scored


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()
    where = paths(args.mock)
    for phase in ("pilot", "pilot2", PILOT, "main"):
        scored = score_phase(phase, where)
        if not scored:
            print(f"{phase}: no raw logs yet")
            continue
        waiting = sum(s["needs_judge"] for s in scored)
        print(f"{phase}: scored {len(scored)} calls; {waiting} await the refusal judge")


if __name__ == "__main__":
    main()
