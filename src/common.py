"""Shared paths, configuration loading and JSONL helpers."""

import copy
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("STRESS_ROOT", Path.cwd()))
CONFIG_DIR = ROOT / "config"
ITEMS_DIR = ROOT / "data" / "items"

TASKS = ("T1", "T2", "T3", "T4")
FRAMINGS = ("F0", "F1", "F2", "F3")
CONSTRAINTS = ("C0", "C1", "C2")


@lru_cache(maxsize=32)
def _parse_yaml(path: str, modified_ns: int) -> dict:
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_yaml(path: Path) -> dict:
    """Parse once per file version; callers get their own copy."""
    return copy.deepcopy(_parse_yaml(str(path), os.stat(path).st_mtime_ns))


def experiment_config() -> dict:
    return load_yaml(CONFIG_DIR / "experiment.yaml")


def models_config() -> dict:
    return load_yaml(CONFIG_DIR / "models.yaml")["models"]


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def append_jsonl(path: Path, records: list[dict]) -> None:
    """Append records and force them to disk, so a crash cannot lose logged calls."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    path.write_text(text, encoding="utf-8")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
