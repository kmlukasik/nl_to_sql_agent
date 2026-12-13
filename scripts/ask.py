import argparse

from nl_to_sql_agent.agent.react import ReActAgent
from nl_to_sql_agent.agent.tools import Toolbox
from nl_to_sql_agent.db.executor import connect_readonly
from nl_to_sql_agent.llm.ollama_llm import OllamaLLM

p = argparse.ArgumentParser()
p.add_argument("--db", required=True, help="ścieżka do pliku .sqlite")
p.add_argument("--model", required=True, help="tag modelu z ollama list")
p.add_argument("--question", required=True)
args = p.parse_args()

agent = ReActAgent(OllamaLLM(model=args.model), Toolbox(connect_readonly(args.db)))
res = agent.run(args.question)

for i, s in enumerate(res.steps, 1):
    print(f"\n--- krok {i} ({s.latency_s:.1f}s, {s.tokens_in}+{s.tokens_out} tok) ---")
    print("Thought:", s.thought)
    print("Action:", s.action, "|", s.action_input)
    if s.observation:
        print("Observation:", s.observation[:500])

print("\n=== ODPOWIEDŹ ===")
print(res.answer)
print("SQL:", res.final_sql)
print(f"sukces={res.success}, iteracje={res.iterations}, "
      f"tokeny={res.tokens_in}+{res.tokens_out}, czas={res.latency_s:.1f}s")