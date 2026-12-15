from collections import Counter
from dataclasses import dataclass, field

from nl_to_sql_agent.agent.parser import parse_final, parse_step
from nl_to_sql_agent.agent.tools import Toolbox
from nl_to_sql_agent.llm.base import LLM

SYSTEM_PROMPT = """You are an expert data analyst who answers questions by querying a SQLite database. The database is READ-ONLY.

Database schema:
{schema}

You work in a loop. In every turn write exactly this format:
Thought: <short reasoning>
Action: <one tool name>
Action Input: <input for the tool>

Then STOP. The system will reply with "Observation: ...". Never write the Observation yourself.

Tools:
- list_tables: lists table names (empty input)
- describe_table: columns, types and foreign keys of a table (input: table name)
- sample_rows: shows 3 example rows of a table (input: table name)
- run_sql: executes ONE SQLite SELECT query (input: the query)
- final_answer: ends the task. The input has two parts:
SQL: <the single SELECT query that answers the question>
ANSWER: <the answer in natural language>

Rules for the final SQL:
- It must be ONE self-contained query that returns exactly what was asked. Never copy values from earlier observations (ids, names) into it; use joins and subqueries instead.
- Select only the columns the question asks for, in the order asked. Do not add extra columns (counts, ids, names) unless requested. For "which X has the most/least ..." return only X, not the count.
- Prefer existing columns of the schema over recomputing them.
- For "both A and B", "either A or B" and "not ... any" use INTERSECT, UNION, EXCEPT or NOT IN, not OR / != on a single row.

Rules for working:
- Use only tables and columns that exist in the schema.
- If run_sql returns an error, read it carefully and fix the query.
- If a query returns 0 rows, the filter value is probably written differently in the data (letter case, spaces, format). Look at real values with SELECT DISTINCT <column> ... LIMIT 20, then retry with a case-insensitive comparison (LOWER, LIKE) or TRIM.
- Before final_answer, check that the final SQL answers exactly the question.
- Base the answer only on query results, never invent data. Answer in the language of the question.

Example:
Question: How many singers are there?
Thought: I need to count rows in the singer table.
Action: run_sql
Action Input: SELECT COUNT(*) FROM singer
"""

FORMAT_ERROR = (
    "ERROR: could not parse your reply. Use exactly:\n"
    "Thought: ...\nAction: <tool name>\nAction Input: <input>"
)
FINAL_FORMAT_ERROR = (
    "ERROR: final_answer must contain two parts:\n"
    "SQL: <the single query that answers the question>\n"
    "ANSWER: <answer in natural language>"
)
REPEAT_WARNING = (
    "WARNING: you already executed this exact action. Do not repeat it: "
    "change the approach or give final_answer."
)


@dataclass
class Step:
    thought: str
    action: str | None
    action_input: str
    observation: str
    sql_status: str | None
    tokens_in: int
    tokens_out: int
    latency_s: float
    raw: str


@dataclass
class AgentResult:
    question: str
    answer: str
    final_sql: str | None
    success: bool
    steps: list[Step] = field(default_factory=list)

    @property
    def iterations(self) -> int:
        return len(self.steps)

    @property
    def tokens_in(self) -> int:
        return sum(s.tokens_in for s in self.steps)

    @property
    def tokens_out(self) -> int:
        return sum(s.tokens_out for s in self.steps)

    @property
    def latency_s(self) -> float:
        return sum(s.latency_s for s in self.steps)


class ReActAgent:
    def __init__(self, llm: LLM, toolbox: Toolbox, max_iters: int = 8):
        self.llm = llm
        self.tools = toolbox
        self.max_iters = max_iters
        self.system_prompt = SYSTEM_PROMPT.replace(
            "{schema}", toolbox.inspector.schema_summary()
        )

    def run(self, question: str) -> AgentResult:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": f"Question: {question}"},
        ]
        steps: list[Step] = []
        seen: Counter = Counter()
        last_ok_sql: str | None = None

        for _ in range(self.max_iters):
            resp = self.llm.chat(messages, stop=["Observation:"])
            raw = resp.text.strip()
            messages.append({"role": "assistant", "content": raw})
            parsed = parse_step(raw)

            def log(thought, action, inp, obs, status=None):
                steps.append(Step(thought, action, inp, obs, status,
                                  resp.tokens_in, resp.tokens_out, resp.latency_s, raw))

            if parsed is None:
                log("", None, "", FORMAT_ERROR)
                messages.append({"role": "user", "content": f"Observation: {FORMAT_ERROR}"})
                continue

            if parsed.action == "final_answer":
                sql, answer = parse_final(parsed.action_input)
                obs, out = None, None
                if not sql or not answer:
                    obs = FINAL_FORMAT_ERROR
                else:
                    out = self.tools.call("run_sql", sql)
                    if out.sql_status == "error":
                        obs = f"ERROR: your final SQL failed. {out.observation}"
                if obs:
                    log(parsed.thought, parsed.action, parsed.action_input, obs)
                    messages.append({"role": "user", "content": f"Observation: {obs}"})
                    continue
                log(parsed.thought, parsed.action, parsed.action_input, "", out.sql_status)
                return AgentResult(question, answer, sql, True, steps)

            key = (parsed.action, " ".join(parsed.action_input.split()))
            seen[key] += 1
            if seen[key] > 1:
                log(parsed.thought, parsed.action, parsed.action_input, REPEAT_WARNING)
                messages.append({"role": "user", "content": f"Observation: {REPEAT_WARNING}"})
                if seen[key] >= 3:
                    break
                continue

            out = self.tools.call(parsed.action, parsed.action_input)
            if out.sql_status in ("ok", "empty"):
                last_ok_sql = parsed.action_input
            log(parsed.thought, parsed.action, parsed.action_input, out.observation, out.sql_status)
            messages.append({"role": "user", "content": f"Observation: {out.observation}"})

        answer = "Nie udało się uzyskać wiarygodnej odpowiedzi w limicie kroków."
        if last_ok_sql:
            answer += f" Ostatnie poprawne zapytanie: {last_ok_sql}"
        return AgentResult(question, answer, last_ok_sql, False, steps)