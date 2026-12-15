import json
import sys
from pathlib import Path

import pandas as pd

from nl_to_sql_agent.db.executor import connect_readonly, run_select
from nl_to_sql_agent.eval.spider import load_spider

name = sys.argv[1]
path = Path("runs") / name / "results.jsonl"
rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l]
df = pd.DataFrame(rows)

# Baseline (bez agenta) nie ma pól 'success' ani kroków run_sql.
is_baseline = "valid_sql" in df.columns and "success" not in df.columns

# Lista ZWERIFIKOWANYCH artefaktów zbioru (idx -> opis), wspólna dla wszystkich przebiegów.
art_path = Path("spider_artifacts.json")
artifacts = (
    {int(k): v for k, v in json.loads(art_path.read_text(encoding="utf-8")).items()}
    if art_path.exists()
    else {}
)

examples = {e.idx: e for e in load_spider("data/spider")}


def gold_rows(idx: int):
    ex = examples[idx]
    conn = connect_readonly(ex.db_path)
    res = run_select(conn, ex.gold_sql, max_rows=1_000_000, timeout_s=30)
    conn.close()
    return len(res.rows) if res.ok else None


df["gold_rows"] = df["idx"].apply(gold_rows)

valid = df[df["ex"].notna()]  # pomijamy pytania, gdzie gold SQL się nie wykonał
excluded = valid[valid["idx"].isin(artifacts)]
clean = valid[~valid["idx"].isin(artifacts)]

print(f"Pytania: {len(df)} (z gold SQL wykonywalnym: {len(valid)})")
print(f"Execution Accuracy (wszystkie):                 {valid['ex'].mean():.1%}  [n={len(valid)}]")
print(
    f"Execution Accuracy (bez zweryf. artefaktów):    {clean['ex'].mean():.1%}  "
    f"[n={len(clean)}, wykluczono {len(excluded)}: {sorted(excluded['idx'].tolist())}]"
)

if is_baseline:
    print(f"Valid SQL (pytania z wykonującym się SQL):      {df['valid_sql'].mean():.1%}")
else:
    def sql_steps(steps):
        return [s for s in steps if s["action"] == "run_sql"]

    n_sql = sum(len(sql_steps(s)) for s in df["steps"])
    n_err = sum(1 for s in df["steps"] for x in sql_steps(s) if x["sql_status"] == "error")
    first = df["steps"].apply(lambda s: (sql_steps(s) or [{}])[0].get("sql_status"))
    failed_first = df[first.isin(["error", "empty"])]

    print(f"Valid SQL Rate:         {1 - n_err / max(n_sql, 1):.1%}  ({n_sql} zapytań run_sql)")
    print(f"Pierwsza próba błędna:  {len(failed_first)} pytań")
    if len(failed_first):
        print(f"Recovery Rate (EX):     {failed_first['ex'].mean():.1%}")
        print(f"Recovery (agent skończył z sukcesem): {failed_first['success'].mean():.1%}")
    print(f"Zakończone sukcesem (final_answer): {df['success'].mean():.1%}")

print(f"Średnio iteracji:       {df['iterations'].mean():.2f}")
print(f"Średni czas / pytanie:  {df['latency_s'].mean():.1f}s")
print(f"Średnio tokenów:        {df['tokens_in'].mean():.0f} in / {df['tokens_out'].mean():.0f} out")

empty_gold = valid[valid["gold_rows"] == 0]
if len(empty_gold):
    print("\nPytania z pustym wynikiem gold SQL (pusta odpowiedź bywa poprawna!):")
    for _, r in empty_gold.iterrows():
        tag = "ARTEFAKT" if r["idx"] in artifacts else ""
        print(f"  {r['idx']:>4} {r['db_id']:<28} ex={r['ex']!s:<6} {tag}")
