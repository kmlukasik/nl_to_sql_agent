import re
from dataclasses import dataclass

ACTION_RE = re.compile(r"^\s*Action\s*:\s*`?(\w+)`?", re.I | re.M)
INPUT_RE = re.compile(r"^\s*Action\s+Input\s*:\s*(.*)", re.I | re.M | re.S)
THOUGHT_RE = re.compile(r"^\s*Thought\s*:\s*(.*?)(?=^\s*Action\s*:|\Z)", re.I | re.M | re.S)
FENCE_RE = re.compile(r"^```[a-zA-Z]*\s*\n?(.*?)\n?```\s*$", re.S)
SQL_RE = re.compile(r"^\s*SQL\s*:\s*(.*?)(?=^\s*ANSWER\s*:|\Z)", re.I | re.M | re.S)
ANS_RE = re.compile(r"^\s*ANSWER\s*:\s*(.*)", re.I | re.M | re.S)


@dataclass
class ParsedStep:
    thought: str
    action: str
    action_input: str


def _clean_input(text: str) -> str:
    text = text.split("Observation:")[0].strip()
    m = FENCE_RE.match(text)
    if m:
        text = m.group(1).strip()
    return text


def parse_step(text: str) -> ParsedStep | None:
    a = ACTION_RE.search(text)
    if not a:
        return None
    t = THOUGHT_RE.search(text)
    i = INPUT_RE.search(text, a.end())
    return ParsedStep(
        thought=t.group(1).strip() if t else "",
        action=a.group(1).strip().lower(),
        action_input=_clean_input(i.group(1)) if i else "",
    )

def parse_final(text: str) -> tuple[str | None, str]:
    s = SQL_RE.search(text)
    a = ANS_RE.search(text)
    sql = _clean_input(s.group(1)) if s else None
    answer = a.group(1).strip() if a else ""
    return sql or None, answer