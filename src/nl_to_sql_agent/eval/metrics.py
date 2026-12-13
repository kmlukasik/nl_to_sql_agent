import sqlite3

from nl_to_sql_agent.db.executor import run_select


def _norm(v):
    if isinstance(v, float):
        return int(v) if v.is_integer() else round(v, 6)
    return v


def _cols(rows: list[tuple], ordered: bool) -> list[tuple]:
    cols = zip(*rows)
    keyed = [tuple(repr(_norm(v)) for v in c) for c in cols]
    if not ordered:
        keyed = [tuple(sorted(c)) for c in keyed]
    return sorted(keyed)


def results_match(gold: list[tuple], pred: list[tuple], ordered: bool) -> bool:
    """Styl oficjalnego Spidera: kolejność kolumn nie ma znaczenia,
    kolejność wierszy tylko przy ORDER BY w zapytaniu wzorcowym."""
    if len(gold) != len(pred):
        return False
    return _cols(gold, ordered) == _cols(pred, ordered)


def execution_match(conn: sqlite3.Connection, gold_sql: str, pred_sql: str | None) -> bool | None:
    """True/False, albo None gdy samo zapytanie wzorcowe się nie wykonało."""
    gold = run_select(conn, gold_sql, max_rows=1_000_000, timeout_s=30)
    if not gold.ok:
        return None
    if not pred_sql:
        return False
    pred = run_select(conn, pred_sql, max_rows=1_000_000, timeout_s=30)
    if not pred.ok:
        return False
    return results_match(gold.rows, pred.rows, ordered="order by" in gold_sql.lower())