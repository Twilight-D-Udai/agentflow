"""Factory for creating LLM clients (Anthropic Claude, Ollama, and Demo simulator)."""

from __future__ import annotations

import json
import re
from typing import Callable, TypeVar

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.schemas import ProviderName

SchemaT = TypeVar("SchemaT", bound=BaseModel)


def _extract_json_block(raw_text: str) -> str:
    """Extract the first JSON object from model text output."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, flags=re.DOTALL)
    if fenced:
        return fenced.group(1)

    start = raw_text.find("{")
    end = raw_text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return raw_text[start : end + 1]
    return raw_text.strip()


class AgentLLMClient:
    """Unified interface over Anthropic, Ollama, and Demo simulation mode."""

    def __init__(
        self,
        provider: ProviderName,
        model_name: str,
        chat_model: BaseChatModel | None = None,
    ) -> None:
        self.provider = provider
        self.model_name = model_name
        self.chat_model = chat_model

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[SchemaT],
        demo_builder: Callable[[], SchemaT],
    ) -> SchemaT:
        """Invoke the LLM and parse a validated Pydantic schema."""
        if self.chat_model is None:
            return demo_builder()

        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        strict_system = (
            f"{system_prompt}\n\n"
            "You MUST respond with valid JSON matching this JSON schema exactly "
            "(no markdown commentary outside JSON):\n"
            f"{schema_json}"
        )

        # Try LangChain native structured output first (works cleanly on Claude & tool-capable Ollama models).
        try:
            structured_model = self.chat_model.with_structured_output(schema)
            result = structured_model.invoke(
                [
                    SystemMessage(content=strict_system),
                    HumanMessage(content=user_prompt),
                ]
            )
            if isinstance(result, schema):
                return result
            if isinstance(result, dict):
                return schema.model_validate(result)
        except Exception:
            # Fall back to raw completion + JSON extraction for local Ollama models without tool calling.
            pass

        response = self.chat_model.invoke(
            [
                SystemMessage(content=strict_system),
                HumanMessage(content=user_prompt),
            ]
        )
        content = response.content if isinstance(response.content, str) else str(response.content)
        json_text = _extract_json_block(content)
        return schema.model_validate_json(json_text)

    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        demo_builder: Callable[[], str],
    ) -> str:
        """Invoke the LLM to generate a formatted markdown response."""
        if self.chat_model is None:
            return demo_builder()

        response = self.chat_model.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )
        return response.content if isinstance(response.content, str) else str(response.content)


def build_llm_client(
    provider: ProviderName | None = None,
    model: str | None = None,
    api_key: str | None = None,
    ollama_base_url: str | None = None,
    settings: Settings | None = None,
) -> AgentLLMClient:
    """Construct an AgentLLMClient for Anthropic, Ollama, or Demo mode."""
    cfg = settings or get_settings()
    chosen_provider: ProviderName = provider or cfg.default_llm_provider

    if chosen_provider == "anthropic":
        resolved_key = (api_key or cfg.anthropic_api_key).strip()
        if not resolved_key:
            raise ValueError(
                "Anthropic provider selected, but ANTHROPIC_API_KEY is not configured. "
                "Provide an API key in the UI or .env file, or select Ollama / Demo mode."
            )
        from langchain_anthropic import ChatAnthropic

        chosen_model = (model or cfg.anthropic_model).strip()
        chat_model = ChatAnthropic(
            model=chosen_model,
            anthropic_api_key=resolved_key,
            temperature=0.2,
            max_tokens=4096,
        )
        return AgentLLMClient(provider="anthropic", model_name=chosen_model, chat_model=chat_model)

    if chosen_provider == "ollama":
        from langchain_ollama import ChatOllama

        chosen_model = (model or cfg.ollama_model).strip()
        base_url = (ollama_base_url or cfg.ollama_base_url).strip()
        chat_model = ChatOllama(
            model=chosen_model,
            base_url=base_url,
            temperature=0.2,
        )
        return AgentLLMClient(provider="ollama", model_name=chosen_model, chat_model=chat_model)

    return AgentLLMClient(
        provider="demo",
        model_name=model or "agentflow-demo-simulator-v1",
        chat_model=None,
    )


def discover_ollama_models(base_url: str | None = None, timeout: float = 1.5) -> tuple[bool, list[str]]:
    """Probe local Ollama daemon for available models without failing if offline."""
    url = (base_url or get_settings().ollama_base_url).rstrip("/")
    try:
        resp = httpx.get(f"{url}/api/tags", timeout=timeout)
        if resp.status_code != 200:
            return False, []
        payload = resp.json()
        models = [item["name"] for item in payload.get("models", []) if "name" in item]
        return True, models
    except Exception:
        return False, []
