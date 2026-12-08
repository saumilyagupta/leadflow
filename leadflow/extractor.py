"""Qualification extraction: LLM with schema validation, repair, retries and fallbacks.

Failure ladder (each step is recorded in ExtractionResult and the audit log):
  primary model -> repair turn on malformed/invalid output -> retry on timeout
  -> fallback model (same ladder) -> deterministic heuristic extractor (degraded mode).
"""
import json
import re
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from pydantic import ValidationError

from leadflow.heuristic import heuristic_extract
from leadflow.llm import LLMClient, LLMError, LLMFatalError
from leadflow.models import Extraction, ExtractionResult

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"
EVIDENCE_FIELDS = {
    "budget_text": ("budget_inr", "budget_text"),
    "timeline_text": ("timeline_days", "timeline_text"),
    "role_text": ("is_decision_maker", "role_text"),
    "company": ("company",),
    "location": ("location",),
}


class ExtractionError(Exception):
    def __init__(self, message: str, attempts: int, last_output: Optional[str] = None):
        super().__init__(message)
        self.attempts = attempts
        self.last_output = last_output


def load_prompt(name: str) -> str:
    return (PROMPT_DIR / (name + ".md")).read_text(encoding="utf-8")


def wrap_lead_text(text: str) -> str:
    # Neutralise any attempt to close the data fence from inside the lead text.
    safe = re.sub(r"</?\s*lead_message\s*>", "[tag removed]", text, flags=re.I)
    return "<lead_message>\n" + safe + "\n</lead_message>"


def parse_json_object(raw: str) -> dict:
    """Tolerate code fences and leading prose; return the first JSON object."""
    cleaned = re.sub(r"```(?:json)?", "", raw or "").strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found")
    return json.loads(cleaned[start : end + 1])


def _normalise_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def verify_evidence(extraction: Extraction, source_text: str) -> Tuple[Extraction, List[str]]:
    """Drop fields whose supporting quote does not appear verbatim in the source text."""
    haystack = _normalise_ws(source_text)
    updates: Dict[str, object] = {}
    dropped: List[str] = []
    for quote_field, fields in EVIDENCE_FIELDS.items():
        quote = getattr(extraction, quote_field)
        has_value = any(getattr(extraction, f) is not None for f in fields)
        if not has_value:
            continue
        if quote and _normalise_ws(quote) in haystack:
            continue
        for f in fields:
            updates[f] = None
        dropped.append(fields[0])
    return extraction.model_copy(update=updates), dropped


class LLMExtractor:
    def __init__(
        self,
        clients: Sequence[LLMClient],
        prompt_version: str = "v1",
        attempts_per_client: int = 3,
        sleeper: Callable[[float], None] = time.sleep,
        base_delay_s: float = 0.5,
    ):
        if not clients:
            raise ValueError("at least one LLM client is required")
        self._clients = list(clients)
        self.prompt_version = prompt_version
        self._system = load_prompt("extract_" + prompt_version)
        self._repair = load_prompt("repair_v1")
        self._attempts = attempts_per_client
        self._sleep = sleeper
        self._delay = base_delay_s
        self.name = "llm:" + prompt_version

    def _run_client(self, client: LLMClient, text: str, counters: dict) -> Tuple[Extraction, str, str]:
        messages = [{"role": "user", "content": wrap_lead_text(text)}]
        last_output, last_error = None, "no attempt made"
        for attempt in range(self._attempts):
            counters["attempts"] += 1
            try:
                response = client.complete(self._system, messages)
            except LLMFatalError as exc:
                last_error = "{}: {}".format(type(exc).__name__, exc)
                break  # retrying an auth/model error only burns time
            except LLMError as exc:
                last_error = "{}: {}".format(type(exc).__name__, exc)
                self._sleep(self._delay * (2 ** attempt))
                continue
            counters["input_tokens"] += response.input_tokens
            counters["output_tokens"] += response.output_tokens
            last_output = response.text
            try:
                data = parse_json_object(response.text)
                data.pop("evidence", None)
                return Extraction.model_validate(data), response.model, response.text
            except (ValueError, ValidationError) as exc:
                error = str(exc)[:500]
                last_error = "invalid output: " + error[:200]
                messages = messages + [
                    {"role": "assistant", "content": response.text or "(empty)"},
                    {"role": "user", "content": self._repair.format(error=error)},
                ]
        raise ExtractionError("{} exhausted ({})".format(client.model, last_error),
                              counters["attempts"], last_output)

    def extract(self, text: str) -> ExtractionResult:
        counters = {"attempts": 0, "input_tokens": 0, "output_tokens": 0}
        last_error: Optional[ExtractionError] = None
        reasons: List[str] = []
        for index, client in enumerate(self._clients):
            try:
                extraction, model, raw = self._run_client(client, text, counters)
            except ExtractionError as exc:
                last_error = exc
                reasons.append(str(exc))
                continue
            verified, dropped = verify_evidence(extraction, text)
            return ExtractionResult(
                extraction=verified,
                extractor=self.name,
                model=model,
                prompt_version=self.prompt_version,
                attempts=counters["attempts"],
                used_fallback=index > 0,
                dropped_fields=dropped,
                input_tokens=counters["input_tokens"],
                output_tokens=counters["output_tokens"],
                raw_output=raw,
            )
        raise ExtractionError(
            "all LLM clients failed: " + "; ".join(reasons),
            counters["attempts"],
            last_error.last_output if last_error else None,
        )


class HeuristicExtractor:
    name = "heuristic:v1"
    prompt_version = None

    def extract(self, text: str) -> ExtractionResult:
        return ExtractionResult(extraction=heuristic_extract(text), extractor=self.name)


def degraded_extraction(text: str) -> ExtractionResult:
    """Used by the pipeline when every LLM attempt failed."""
    result = HeuristicExtractor().extract(text)
    return result.model_copy(update={"used_fallback": True, "extractor": "heuristic:degraded"})


class ChainExtractor:
    """Try extractors in order (e.g. Jev -> gpt-4o-mini); the first success wins.

    Raises ExtractionError only if every extractor fails, so the pipeline can still fall
    back to the deterministic heuristic (degraded mode) and queue the error.
    """

    def __init__(self, extractors: Sequence):
        if not extractors:
            raise ValueError("ChainExtractor needs at least one extractor")
        self._extractors = list(extractors)
        self.name = " > ".join(e.name for e in self._extractors)
        self.prompt_version = self._extractors[0].prompt_version

    def extract(self, text: str) -> ExtractionResult:
        reasons: List[str] = []
        attempts = 0
        for index, extractor in enumerate(self._extractors):
            try:
                result = extractor.extract(text)
            except ExtractionError as exc:
                reasons.append("{}: {}".format(extractor.name, exc))
                attempts += exc.attempts
                continue
            if index == 0:
                return result
            return result.model_copy(update={"used_fallback": True, "attempts": attempts + result.attempts})
        raise ExtractionError("all extractors failed: " + "; ".join(reasons), attempts)
