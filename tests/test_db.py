import sqlite3

import pytest

from nl_to_sql_agent.db.executor import connect_readonly, run_select
from nl_to_sql_agent.db.safety import validate_select
from nl_to_sql_agent.db.schema import SchemaInspector


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.sqlite"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE singer (id INTEGER PRIMARY KEY, name TEXT, age INT)")
    c.executemany("INSERT INTO singer VALUES (?,?,?)", [(1, "Ann", 25), (2, "Bob", 40)])
    c.commit()
    c.close()
    return path


@pytest.mark.parametrize("sql", [
    "SELECT * FROM singer",
    "select name from singer where age > 30;",
    "WITH x AS (SELECT * FROM singer) SELECT * FROM x",
    "SELECT 1 UNION SELECT 2",
])
def test_valid_selects(sql):
    assert validate_select(sql)[0]


@pytest.mark.parametrize("sql", [
    "DROP TABLE singer",
    "DELETE FROM singer",
    "UPDATE singer SET age = 1",
    "INSERT INTO singer VALUES (3,'C',1)",
    "SELECT 1; DROP TABLE singer",
    "PRAGMA table_info(singer)",
    "ATTACH DATABASE 'x.db' AS x",
    "",
])
def test_rejected(sql):
    assert not validate_select(sql)[0]


def test_run_select_ok(db):
    res = run_select(connect_readonly(db), "SELECT name FROM singer WHERE age > 30")
    assert res.ok and res.rows == [("Bob",)]


def test_run_select_sql_error(db):
    res = run_select(connect_readonly(db), "SELECT nope FROM singer")
    assert not res.ok and "nope" in res.error


def test_readonly_blocks_writes(db):
    with pytest.raises(sqlite3.OperationalError):
        connect_readonly(db).execute("DELETE FROM singer")


def test_row_limit(db):
    res = run_select(connect_readonly(db), "SELECT * FROM singer", max_rows=1)
    assert len(res.rows) == 1 and res.truncated


def test_schema(db):
    s = SchemaInspector(connect_readonly(db))
    assert s.list_tables() == ["singer"]
    assert "name TEXT" in s.describe_table("singer")
    assert s.describe_table("nope").startswith("ERROR")