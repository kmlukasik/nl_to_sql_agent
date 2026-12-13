import argparse
import json
import time
from dataclasses import asdict
from pathlib import Path

from nl_to_sql_agent.agent.react import ReActAgent
from nl_to_sql_agent.agent.tools import Toolbox
from nl_to_sql_agent.db.executor import connect_readonly
from nl_to_sql_agent.eval.metrics import execution_match
from nl_to_sql_agent.eval.spider import load_spider, select_subset
from nl_to_sql_agent.llm.ollama_llm import OllamaLLM

p = argparse.ArgumentParser()
p.add_argument("--model", required=True)
p.add_argument("--name", required=True, help="nazwa eksperymentu, katalog runs/<name>")
p.add_argument("--part", choices=["tune", "final"], default="tune")
p.add_argument("--n", type=int, default=50)
p.add_argument("--max-iters", type=int, default=8)
p.add_argument("--num-ctx", type=int, default=8192)
p.add_argument("--think", action="store_true")
p.add_argument("--spider-root", default="data/spider")
args = p.parse_args()

out_dir = Path("runs") / args.name
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "config.json").write_text(json.dumps(vars(args), indent=2), encoding="utf-8")
results_path = out_dir / "results.jsonl"

done = set()
if results_path.exists():  # wznawianie przerwanego przebiegu
    done = {json.loads(l)["idx"] for l in results_path.read_text(encoding="utf-8").splitlines() if l}

examples = select_subset(load_spider(args.spider_root), args.part, args.n)
llm = OllamaLLM(model=args.model, think=args.think, num_ctx=args.num_ctx)

with results_path.open("a", encoding="utf-8") as f:
    for k, ex in enumerate(examples, 1):
        if ex.idx in done:
            continue
        conn = connect_readonly(ex.db_path)
        agent = ReActAgent(llm, Toolbox(conn), max_iters=args.max_iters)
        rec = {"idx": ex.idx, "db_id": ex.db_id, "question": ex.question, "gold_sql": ex.gold_sql}
        try:
            res = agent.run(ex.question)
            rec.update(
                final_sql=res.final_sql, answer=res.answer, success=res.success,
                ex=execution_match(conn, ex.gold_sql, res.final_sql),
                iterations=res.iterations, tokens_in=res.tokens_in,
                tokens_out=res.tokens_out, latency_s=res.latency_s,
                steps=[asdict(s) for s in res.steps],
            )
        except Exception as e:  # pojedyncza awaria nie przerywa całego przebiegu
            rec.update(error=repr(e), success=False, ex=False, steps=[])
        conn.close()
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        print(f"[{k}/{len(examples)}] ex={rec['ex']} iters={rec.get('iterations')} {ex.question[:60]}")