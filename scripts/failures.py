import json
import sys
from pathlib import Path

path = Path("runs") / sys.argv[1] / "results.jsonl"
for line in path.read_text(encoding="utf-8").splitlines():
    r = json.loads(line)
    if r.get("ex") is True:
        continue
    print("=" * 80)
    print(f"[{r['idx']}] {r['db_id']} | iters={r.get('iterations')} | ex={r.get('ex')}")
    print("Q:   ", r["question"])
    print("GOLD:", r["gold_sql"])
    print("PRED:", r.get("final_sql"))
    for s in r.get("steps", []):
        if s["action"] == "run_sql" and s["sql_status"] != "ok":
            print("  ->", s["sql_status"], "|", s["observation"][:150].replace("\n", " "))