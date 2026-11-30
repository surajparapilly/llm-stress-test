import pytest

from common import ITEMS_DIR, TASKS, read_jsonl


@pytest.fixture(scope="session")
def items():
    return {
        (item_set, task): read_jsonl(ITEMS_DIR / item_set / f"{task}.jsonl")
        for item_set in ("v1", "pilot")
        for task in TASKS
    }
