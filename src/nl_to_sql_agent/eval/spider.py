import json
import random
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Example:
    idx: int
    db_id: str
    question: str
    gold_sql: str
    db_path: Path


def load_spider(root: str | Path = "data/spider", split: str = "dev") -> list[Example]:
    root = Path(root)
    data = json.loads((root / f"{split}.json").read_text(encoding="utf-8"))
    return [
        Example(
            idx=i,
            db_id=d["db_id"],
            question=d["question"],
            gold_sql=d["query"],
            db_path=root / "database" / d["db_id"] / f"{d['db_id']}.sqlite",
        )
        for i, d in enumerate(data)
    ]


def select_subset(
    examples: list[Example], part: str, n: int | None, seed: int = 42, tune_size: int = 150
) -> list[Example]:
    """Stały podział: 'tune' do strojenia promptu, 'final' do wyników końcowych."""
    shuffled = examples[:]
    random.Random(seed).shuffle(shuffled)
    pool = shuffled[:tune_size] if part == "tune" else shuffled[tune_size:]
    return pool[:n] if n else pool