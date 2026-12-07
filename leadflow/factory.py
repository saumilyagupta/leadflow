"""Wire a Pipeline from Settings: LLM extractor when an API key exists, heuristic otherwise."""
from typing import Optional

from leadflow.config import Settings
from leadflow.delivery import Deliverer, SimulatedDeliverer
from leadflow.extractor import HeuristicExtractor, LLMExtractor
from leadflow.llm import AnthropicClient
from leadflow.pipeline import Pipeline
from leadflow.repository import Repository


def build_extractor(settings: Settings, prompt_version: Optional[str] = None,
                    model: Optional[str] = None):
    if not settings.anthropic_api_key:
        return HeuristicExtractor()
    primary = AnthropicClient(settings.anthropic_api_key, model or settings.primary_model,
                              settings.llm_timeout_s)
    clients = [primary]
    if settings.fallback_model and settings.fallback_model != primary.model:
        clients.append(AnthropicClient(settings.anthropic_api_key, settings.fallback_model,
                                       settings.llm_timeout_s))
    return LLMExtractor(clients, prompt_version=prompt_version or settings.prompt_version)


def build_pipeline(settings: Optional[Settings] = None, db_path: Optional[str] = None,
                   deliverer: Optional[Deliverer] = None) -> Pipeline:
    settings = settings or Settings.from_env()
    repo = Repository(db_path or settings.db_path)
    return Pipeline(repo, settings, build_extractor(settings), deliverer or SimulatedDeliverer(echo=True))
