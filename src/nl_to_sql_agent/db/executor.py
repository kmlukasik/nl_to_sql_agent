import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

from .safety import validate_select


@dataclass
class QueryResult:
    ok: bool
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    truncated: bool = False
    error: str | None = None


def connect_readonly(db_path: str | Path) -> sqlite3.Connection:
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.execute("PRAGMA query_only = ON")
    conn.text_factory = lambda b: b.decode("utf-8", errors="replace")
    return conn


def run_select(
    conn: sqlite3.Connection,
    sql: str,
    max_rows: int = 100,
    timeout_s: float = 10.0,
) -> QueryResult:
    ok, msg = validate_select(sql)
    if not ok:
        return QueryResult(ok=False, error=msg)

    deadline = time.monotonic() + timeout_s
    # zwrócenie wartości != 0 przerywa zapytanie
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    try:
        cur = conn.execute(sql)
        columns = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(max_rows + 1)
        truncated = len(rows) > max_rows
        return QueryResult(True, columns, rows[:max_rows], truncated)
    except sqlite3.Error as e:
        if "interrupted" in str(e).lower():
            return QueryResult(False, error=f"Query timed out after {timeout_s}s.")
        return QueryResult(False, error=f"SQLite error: {e}")
    finally:
        conn.set_progress_handler(None, 0)


def format_result(res: QueryResult, max_chars: int = 2000) -> str:
    """Tekstowa obserwacja dla agenta."""
    if not res.ok:
        return f"ERROR: {res.error}"
    if not res.rows:
        return (
            "WARNING: the query returned 0 rows. Check the values used in "
            "filters (spelling, letter case, format) with sample_rows."
        )
    lines = [" | ".join(res.columns)]
    lines += [" | ".join("NULL" if v is None else str(v) for v in r) for r in res.rows]
    text = "\n".join(lines)
    if len(text) > max_chars:
        text = text[:max_chars] + "\n... (output truncated)"
    elif res.truncated:
        text += f"\n... (showing first {len(res.rows)} rows only)"
    return text