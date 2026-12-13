import sqlite3
from dataclasses import dataclass

from nl_to_sql_agent.db.executor import QueryResult, format_result, run_select
from nl_to_sql_agent.db.schema import SchemaInspector

TOOL_NAMES = ["list_tables", "describe_table", "sample_rows", "run_sql", "final_answer"]


@dataclass
class ToolOutput:
    observation: str
    sql_status: str | None = None  # "ok" | "error" | "empty" (tylko dla run_sql)
    result: QueryResult | None = None


class Toolbox:
    def __init__(self, conn: sqlite3.Connection, max_rows: int = 100, timeout_s: float = 10.0):
        self.conn = conn
        self.inspector = SchemaInspector(conn)
        self.max_rows = max_rows
        self.timeout_s = timeout_s

    @staticmethod
    def _clean_name(arg: str) -> str:
        return arg.strip().strip("`\"'[]")

    def call(self, name: str, arg: str) -> ToolOutput:
        if name == "list_tables":
            return ToolOutput(", ".join(self.inspector.list_tables()))
        if name == "describe_table":
            return ToolOutput(self.inspector.describe_table(self._clean_name(arg)))
        if name == "sample_rows":
            return ToolOutput(self.inspector.sample_rows(self._clean_name(arg), 3))
        if name == "run_sql":
            res = run_select(self.conn, arg, self.max_rows, self.timeout_s)
            status = "error" if not res.ok else ("empty" if not res.rows else "ok")
            return ToolOutput(format_result(res), status, res)
        return ToolOutput(
            f"ERROR: unknown tool '{name}'. Available tools: {', '.join(TOOL_NAMES)}"
        )