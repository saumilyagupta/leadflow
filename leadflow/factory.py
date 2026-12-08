"""Wire a Pipeline from Settings: LLM extractor when a provider key exists, heuristic otherwise."""
from typing import Optional

from leadflow.config import Settings
from leadflow.delivery import Deliverer, SimulatedDeliverer
from leadflow.config import PROVIDER_DEFAULT_MODELS
from leadflow.extractor import ChainExtractor, HeuristicExtractor, LLMExtractor
from leadflow.jev import JevClient, JevExtractor
from leadflow.llm import AnthropicClient, LLMClient, OpenAIClient
from leadflow.pipeline import Pipeline
from leadflow.repository import Repository

CLIENTS = {"openai": OpenAIClient, "anthropic": AnthropicClient}


def make_client(provider: str, api_key: str, model: str, timeout_s: float) -> LLMClient:
    if provider not in CLIENTS:
        raise ValueError("unknown LLM provider: " + str(provider))
    return CLIENTS[provider](api_key, model, timeout_s)


def build_extractor(settings: Settings, prompt_version: Optional[str] = None,
                    model: Optional[str] = None):
    if not settings.llm_provider or not settings.api_key:
        return HeuristicExtractor()
    if settings.llm_provider == "typesafe":
        jev = JevExtractor(JevClient(settings.api_key, model or settings.primary_model, settings.llm_timeout_s))
        if not settings.openai_api_key:
            return jev
        # Jev first; if it is down or rejects the request, gpt-4o-mini (prompt v3c) takes over.
        openai_model = PROVIDER_DEFAULT_MODELS["openai"][0]
        backup = LLMExtractor([OpenAIClient(settings.openai_api_key, openai_model, settings.llm_timeout_s)],
                              prompt_version=prompt_version or settings.prompt_version)
        return ChainExtractor([jev, backup])
    primary = make_client(settings.llm_provider, settings.api_key, model or settings.primary_model,
                          settings.llm_timeout_s)
    clients = [primary]
    if settings.fallback_model and settings.fallback_model != primary.model:
        clients.append(make_client(settings.llm_provider, settings.api_key, settings.fallback_model,
                                   settings.llm_timeout_s))
    return LLMExtractor(clients, prompt_version=prompt_version or settings.prompt_version)


def build_pipeline(settings: Optional[Settings] = None, db_path: Optional[str] = None,
                   deliverer: Optional[Deliverer] = None) -> Pipeline:
    settings = settings or Settings.from_env()
    repo = Repository(db_path or settings.db_path)
    return Pipeline(repo, settings, build_extractor(settings), deliverer or SimulatedDeliverer(echo=True))
