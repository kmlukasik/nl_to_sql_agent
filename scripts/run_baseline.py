import argparse
import json
import re
from pathlib import Path

import pandas as pd

from nl_to_sql_agent.db.executor import connect_readonly, run_select
from nl_to_sql_agent.db.schema import SchemaInspector
from nl_to_sql_agent.eval.metrics import execution_match
from nl_to_sql_agent.eval.spider import load_spider, select_subset
from nl_to_sql_agent.llm.ollama_llm import OllamaLLM

PROMPT = """You are an expert SQLite analyst. Given the database schema, write ONE SQLite SELECT query answering the question. Return only the SQL, no explanations.

Schema:
{schema}

Rules for the SQL:
- It must be ONE self-contained query that returns exactly what was asked.
- Select only the columns the question asks for, in the order asked. Do not add extra columns (counts, ids, names) unless requested. For "which X has the most/least ..." return only X, not the count.
- Prefer existing columns of the schema over recomputing them.
- For "both A and B", "either A or B" and "not ... any" use INTERSECT, UNION, EXCEPT or NOT IN, not OR / != on a single row.
- Use only tables and columns that exist in the schema.

Question: {question}"""

p = argparse.ArgumentParser()
p.add_argument("--model", required=True)
p.add_argument("--name", required=True)
p.add_argument("--part", choices=["tune", "final"], default="tune")
p.add_argument("--n", type=int, default=50)
p.add_argument("--num-ctx", type=int, default=8192)
p.add_argument("--spider-root", default="data/spider")
args = p.parse_args()

out_dir = Path("runs") / args.name
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "config.json").write_text(json.dumps(vars(args), indent=2), encoding="utf-8")
llm = OllamaLLM(model=args.model, num_ctx=args.num_ctx)
examples = select_subset(load_spider(args.spider_root), args.part, args.n)


def extract_sql(text: str) -> str:
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    return (m.group(1) if m else text).strip()


with (out_dir / "results.jsonl").open("w", encoding="utf-8") as f:
    for k, ex in enumerate(examples, 1):
        conn = connect_readonly(ex.db_path)
        schema = SchemaInspector(conn).schema_summary()
        resp = llm.chat(
            [{"role": "user", "content": PROMPT.format(schema=schema, question=ex.question)}]
        )
        sql = extract_sql(resp.text)
        res = run_select(conn, sql)
        rec = {
            "idx": ex.idx, "db_id": ex.db_id, "question": ex.question,
            "gold_sql": ex.gold_sql, "final_sql": sql if res.ok else None,
            "pred_sql_raw": sql, "valid_sql": res.ok, "error": res.error,
            "ex": execution_match(conn, ex.gold_sql, sql),
            "iterations": 1, "tokens_in": resp.tokens_in,
            "tokens_out": resp.tokens_out, "latency_s": resp.latency_s, "steps": [],
        }
        conn.close()
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"[{k}/{len(examples)}] ex={rec['ex']} {ex.question[:60]}")

df = pd.read_json(out_dir / "results.jsonl", lines=True)
v = df[df["ex"].notna()]
print(
    f"\nBASELINE EX: {v['ex'].mean():.1%} | Valid SQL: {df['valid_sql'].mean():.1%} | "
    f"śr. czas: {df['latency_s'].mean():.1f}s | "
    f"tokeny in/out: {df['tokens_in'].mean():.0f}/{df['tokens_out'].mean():.0f}"
)
