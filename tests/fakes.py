"""Deterministic test doubles."""
import json
from typing import Dict, List, Sequence, Union

from leadflow.llm import LLMClient, LLMResponse

Script = Sequence[Union[str, Exception]]


class FakeLLM(LLMClient):
    """Replays a script of responses (strings) or failures (exceptions), in order."""

    def __init__(self, script: Script, model: str = "fake-model"):
        self._script = list(script)
        self.model = model
        self.calls: List[List[Dict[str, str]]] = []

    def complete(self, system, messages):
        self.calls.append(list(messages))
        if not self._script:
            raise AssertionError("FakeLLM script exhausted")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return LLMResponse(text=item, model=self.model, input_tokens=100, output_tokens=50)


def extraction_json(**overrides) -> str:
    data = {
        "need": "website for bakery",
        "service_category": "website",
        "budget_inr": 200000,
        "budget_text": "2 lakh",
        "timeline_days": 14,
        "timeline_text": "2 weeks",
        "is_decision_maker": True,
        "role_text": "I own",
        "company": None,
        "location": None,
        "intent": "purchase",
        "language": "en",
        "evidence": {},
    }
    data.update(overrides)
    return json.dumps(data)


class NoSleep:
    def __init__(self):
        self.delays: List[float] = []

    def __call__(self, seconds: float) -> None:
        self.delays.append(seconds)
