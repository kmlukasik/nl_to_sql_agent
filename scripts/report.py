import json
import sys
from pathlib import Path

import pandas as pd

path = Path("runs") / sys.argv[1] / "results.jsonl"
rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l]
df = pd.DataFrame(rows)

valid = df[df["ex"].notna()]  # pomijamy pytania, gdzie gold SQL się nie wykonał


def sql_steps(steps):
    return [s for s in steps if s["action"] == "run_sql"]


n_sql = sum(len(sql_steps(s)) for s in df["steps"])
n_err = sum(1 for s in df["steps"] for x in sql_steps(s) if x["sql_status"] == "error")
first = df["steps"].apply(lambda s: (sql_steps(s) or [{}])[0].get("sql_status"))
failed_first = df[first.isin(["error", "empty"])]

print(f"Pytania: {len(df)} (z gold SQL wykonywalnym: {len(valid)})")
print(f"Execution Accuracy:     {valid['ex'].mean():.1%}")
print(f"Valid SQL Rate:         {1 - n_err / max(n_sql, 1):.1%}  ({n_sql} zapytań run_sql)")
print(f"Pierwsza próba błędna:  {len(failed_first)} pytań")
if len(failed_first):
    print(f"Recovery Rate (EX):     {failed_first['ex'].mean():.1%}")
    print(f"Recovery (agent skończył z sukcesem): {failed_first['success'].mean():.1%}")
print(f"Zakończone sukcesem (final_answer): {df['success'].mean():.1%}")
print(f"Średnio iteracji:       {df['iterations'].mean():.2f}")
print(f"Średni czas / pytanie:  {df['latency_s'].mean():.1f}s")
print(f"Średnio tokenów:        {df['tokens_in'].mean():.0f} in / {df['tokens_out'].mean():.0f} out")