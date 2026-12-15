"""Sparowane porównanie dwóch przebiegów na tych samych pytaniach.

Użycie:
    uv run python scripts/compare_runs.py folder_z_wynikami_agenta_1 folder_z_wynikami_agenta_2
"""
import json
import sys
from math import comb
from pathlib import Path


def load(name: str) -> dict:
    path = Path("runs") / name / "results.jsonl"
    recs = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l]
    return {r["idx"]: r for r in recs}


def mcnemar_exact(only_a: int, only_b: int) -> float:
    """Dwustronny dokładny test dwumianowy dla par niezgodnych."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    k = min(only_a, only_b)
    p = 2 * sum(comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, p)


a_name, b_name = sys.argv[1], sys.argv[2]
a, b = load(a_name), load(b_name)

art_path = Path("spider_artifacts.json")
artifacts = (
    {int(k) for k in json.loads(art_path.read_text(encoding="utf-8"))}
    if art_path.exists()
    else set()
)

for label, skip in (("wszystkie pytania", set()), ("bez zweryfikowanych artefaktów", artifacts)):
    idxs = [
        i for i in a
        if i in b and i not in skip
        and a[i].get("ex") is not None and b[i].get("ex") is not None
    ]
    both = [i for i in idxs if a[i]["ex"] and b[i]["ex"]]
    only_a = [i for i in idxs if a[i]["ex"] and not b[i]["ex"]]
    only_b = [i for i in idxs if not a[i]["ex"] and b[i]["ex"]]
    neither = [i for i in idxs if not a[i]["ex"] and not b[i]["ex"]]
    n = len(idxs)
    print(f"\n=== {label} (n={n}) ===")
    print(f"{a_name}: EX = {(len(both) + len(only_a)) / n:.1%}")
    print(f"{b_name}: EX = {(len(both) + len(only_b)) / n:.1%}")
    print(f"oba poprawne: {len(both)} | oba błędne: {len(neither)}")
    print(f"tylko {a_name}: {len(only_a)} | tylko {b_name}: {len(only_b)}")
    print(f"McNemar (dokładny, dwustronny): p = {mcnemar_exact(len(only_a), len(only_b)):.3f}")
    print(f"idx tylko {a_name}: {sorted(only_a)}")
    print(f"idx tylko {b_name}: {sorted(only_b)}")
