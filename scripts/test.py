from nl_to_sql_agent.llm.ollama_llm import OllamaLLM

llm = OllamaLLM(model="56671c2ab938")
r = llm.chat([
    {"role": "system", "content": "You are a SQL expert. Reply with SQL only."},
    {"role": "user", "content": "Table singer(id, name, age). List names of singers older than 30."},
])
print(r.text)
print(f"{r.tokens_in} in / {r.tokens_out} out, {r.latency_s:.1f}s")