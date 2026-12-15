"""Pokazuje gold SQL i SQL agenta wraz z FAKTYCZNYMI wynikami (repr, więc widać spacje).

Użycie:
    uv run python scripts/inspect_idx.py qwen_tune_v2 198 247 251
"""
import json
import sys
from pathlib import Path

from nl_to_sql_agent.db.executor import connect_readonly, run_select
from nl_to_sql_agent.eval.spider import load_spider

run = sys.argv[1]
wanted = [int(x) for x in sys.argv[2:]]
examples = {e.idx: e for e in load_spider("data/spider")}

records = {}
for line in (Path("runs") / run / "results.jsonl").read_text(encoding="utf-8").splitlines():
    r = json.loads(line)
    if r["idx"] in wanted:
        records[r["idx"]] = r


def show(conn, label, sql):
    print(f"{label}: {sql}")
    if not sql:
        print("   (brak SQL)")
        return
    res = run_select(conn, sql, max_rows=1_000_000, timeout_s=30)
    if not res.ok:
        print("   BŁĄD:", res.error)
        return
    print(f"   wierszy: {len(res.rows)} | kolumny: {res.columns}")
    for row in res.rows[:5]:
        print("  ", repr(row))


for idx in wanted:
    ex, rec = examples[idx], records.get(idx)
    print("=" * 80)
    print(f"[{idx}] {ex.db_id} | {ex.question}")
    conn = connect_readonly(ex.db_path)
    show(conn, "GOLD", ex.gold_sql)
    if rec:
        print(f"(ex={rec.get('ex')}, success={rec.get('success')}, iteracje={rec.get('iterations')})")
        show(conn, "PRED", rec.get("final_sql"))
    conn.close()
