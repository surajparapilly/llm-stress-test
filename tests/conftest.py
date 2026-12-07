import pytest

from common import ITEMS_DIR, TASKS, read_jsonl


@pytest.fixture(scope="session")
def items():
    """Every item set: main, archived round 1 pilot, current pilot and the difficulty sweep."""
    return {
        (item_set, task): read_jsonl(ITEMS_DIR / item_set / f"{task}.jsonl")
        for item_set in ("v1", "pilot", "pilot2", "pilot3", "sweep")
        for task in TASKS
    }
