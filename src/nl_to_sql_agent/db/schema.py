import sqlite3


class SchemaInspector:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def list_tables(self) -> list[str]:
        cur = self.conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
        return [r[0] for r in cur.fetchall()]

    def _check(self, table: str) -> str | None:
        if table not in self.list_tables():
            return f"ERROR: table '{table}' does not exist. Available: {', '.join(self.list_tables())}"
        return None

    def describe_table(self, table: str) -> str:
        if err := self._check(table):
            return err
        cols = self.conn.execute(f'PRAGMA table_info("{table}")').fetchall()
        fks = self.conn.execute(f'PRAGMA foreign_key_list("{table}")').fetchall()
        parts = []
        for _cid, name, ctype, _notnull, _default, pk in cols:
            parts.append(f"{name} {ctype or ''}{' PK' if pk else ''}".strip())
        out = f'Table "{table}": ' + ", ".join(parts)
        for fk in fks:
            out += f'\n  FK: {table}.{fk[3]} -> {fk[2]}.{fk[4]}'
        return out

    def sample_rows(self, table: str, n: int = 3) -> str:
        if err := self._check(table):
            return err
        cur = self.conn.execute(f'SELECT * FROM "{table}" LIMIT {int(n)}')
        cols = [d[0] for d in cur.description]
        lines = [" | ".join(cols)]
        lines += [" | ".join("NULL" if v is None else str(v) for v in r) for r in cur.fetchall()]
        return "\n".join(lines)

    def schema_summary(self, with_samples: bool = False) -> str:
        blocks = []
        for t in self.list_tables():
            block = self.describe_table(t)
            if with_samples:
                block += "\nSample rows:\n" + self.sample_rows(t, 2)
            blocks.append(block)
        return "\n\n".join(blocks)