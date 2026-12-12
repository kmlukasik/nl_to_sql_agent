import sqlglot
from sqlglot import exp

FORBIDDEN = (
    exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create,
    exp.Alter, exp.Command, exp.Merge, exp.TruncateTable,
)


def validate_select(sql: str) -> tuple[bool, str]:
    """Zwraca (ok, komunikat). Komunikat trafia do agenta jako obserwacja."""
    sql = sql.strip()
    if not sql:
        return False, "Empty SQL query."
    try:
        statements = [s for s in sqlglot.parse(sql, read="sqlite") if s is not None]
    except sqlglot.errors.ParseError as e:
        return False, f"SQL syntax error: {e}"
    if len(statements) != 1:
        return False, "Only a single SQL statement is allowed."
    tree = statements[0]
    if not isinstance(tree, exp.Query):
        return False, "Only SELECT queries are allowed (read-only mode)."
    if any(tree.find(node) for node in FORBIDDEN):
        return False, "Query contains a forbidden operation (read-only mode)."
    return True, "ok"