from dataclasses import dataclass
from typing import Protocol


@dataclass
class LLMResponse:
    text: str
    tokens_in: int
    tokens_out: int
    latency_s: float


class LLM(Protocol):
    name: str

    def chat(self, messages: list[dict], stop: list[str] | None = None) -> LLMResponse: ...