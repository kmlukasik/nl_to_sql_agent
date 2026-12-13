import time

import ollama

from .base import LLMResponse


class OllamaLLM:
    def __init__(
        self,
        model: str,
        temperature: float = 0.0,
        think: bool = False,
        num_ctx: int = 8192,
        seed: int = 42,
    ):
        self.model = model
        self.think = think
        self.name = f"ollama:{model}"
        self.options = {"temperature": temperature, "num_ctx": num_ctx, "seed": seed}
        self.client = ollama.Client()

    def chat(self, messages: list[dict], stop: list[str] | None = None) -> LLMResponse:
        options = dict(self.options)
        if stop:
            options["stop"] = stop
        t0 = time.perf_counter()
        r = self.client.chat(
            model=self.model,
            messages=messages,
            think=self.think,
            options=options,
        )
        return LLMResponse(
            text=r.message.content or "",
            tokens_in=r.prompt_eval_count or 0,
            tokens_out=r.eval_count or 0,
            latency_s=time.perf_counter() - t0,
        )