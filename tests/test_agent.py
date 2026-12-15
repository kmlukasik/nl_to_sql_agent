import sqlite3

import pytest

from nl_to_sql_agent.agent.parser import parse_final, parse_step
from nl_to_sql_agent.agent.react import ReActAgent
from nl_to_sql_agent.agent.tools import Toolbox
from nl_to_sql_agent.db.executor import connect_readonly
from nl_to_sql_agent.llm.base import LLMResponse


class FakeLLM:
    name = "fake"

    def __init__(self, replies):
        self.replies = list(replies)

    def chat(self, messages, stop=None):
        return LLMResponse(self.replies.pop(0), 10, 5, 0.01)


@pytest.fixture
def toolbox(tmp_path):
    path = tmp_path / "t.sqlite"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE singer (id INTEGER PRIMARY KEY, name TEXT, age INT)")
    c.executemany("INSERT INTO singer VALUES (?,?,?)", [(1, "Ann", 25), (2, "Bob", 40)])
    c.commit()
    c.close()
    return Toolbox(connect_readonly(path))


def test_parse_basic():
    p = parse_step("Thought: count\nAction: run_sql\nAction Input: ```sql\nSELECT 1\n```")
    assert p.action == "run_sql" and p.action_input == "SELECT 1" and p.thought == "count"


def test_parse_garbage():
    assert parse_step("I think the answer is 2") is None


def test_parse_final():
    sql, ans = parse_final("SQL: SELECT COUNT(*) FROM singer\nANSWER: There are 2 singers.")
    assert sql == "SELECT COUNT(*) FROM singer"
    assert ans == "There are 2 singers."


def test_parse_final_with_fence():
    sql, ans = parse_final("SQL: ```sql\nSELECT 1\n```\nANSWER: one")
    assert sql == "SELECT 1" and ans == "one"


def test_parse_final_missing_parts():
    assert parse_final("just text") == (None, "")


def test_self_correction(toolbox):
    llm = FakeLLM([
        "Thought: a\nAction: run_sql\nAction Input: SELECT nope FROM singer",
        "Thought: fix\nAction: run_sql\nAction Input: SELECT COUNT(*) FROM singer",
        "Thought: done\nAction: final_answer\nAction Input: SQL: SELECT COUNT(*) FROM singer\nANSWER: There are 2 singers.",
    ])
    res = ReActAgent(llm, toolbox).run("How many singers?")
    assert res.success and res.final_sql == "SELECT COUNT(*) FROM singer"
    assert res.answer == "There are 2 singers."
    assert [s.sql_status for s in res.steps][:2] == ["error", "ok"]


def test_format_error_then_recover(toolbox):
    llm = FakeLLM([
        "no format at all",
        "Thought: ok\nAction: final_answer\nAction Input: SQL: SELECT 1\nANSWER: one",
    ])
    res = ReActAgent(llm, toolbox).run("?")
    assert res.success and res.iterations == 2


def test_iteration_limit(toolbox):
    replies = [f"Thought: x\nAction: run_sql\nAction Input: SELECT {i}" for i in range(5)]
    res = ReActAgent(FakeLLM(replies), toolbox, max_iters=3).run("?")
    assert not res.success and res.iterations == 3


def test_write_blocked(toolbox):
    llm = FakeLLM([
        "Thought: x\nAction: run_sql\nAction Input: DROP TABLE singer",
        "Thought: y\nAction: final_answer\nAction Input: SQL: SELECT 1\nANSWER: cannot",
    ])
    res = ReActAgent(llm, toolbox).run("?")
    assert res.steps[0].sql_status == "error"


def test_final_requires_sql(toolbox):
    llm = FakeLLM([
        "Thought: x\nAction: final_answer\nAction Input: just text",
        "Thought: y\nAction: final_answer\nAction Input: SQL: SELECT COUNT(*) FROM singer\nANSWER: 2",
    ])
    res = ReActAgent(llm, toolbox).run("?")
    assert res.success and res.iterations == 2


def test_final_sql_error_rejected(toolbox):
    llm = FakeLLM([
        "Thought: x\nAction: final_answer\nAction Input: SQL: SELECT nope FROM singer\nANSWER: 2",
        "Thought: y\nAction: final_answer\nAction Input: SQL: SELECT COUNT(*) FROM singer\nANSWER: 2",
    ])
    res = ReActAgent(llm, toolbox).run("?")
    assert res.success and res.final_sql == "SELECT COUNT(*) FROM singer"
