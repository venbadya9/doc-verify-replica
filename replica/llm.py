"""Thin wrapper over Azure OpenAI. Used only in Azure mode."""
import json
from functools import lru_cache

from . import config


@lru_cache(maxsize=1)
def _client():
    from openai import AzureOpenAI
    return AzureOpenAI(api_key=config.OPENAI_KEY, azure_endpoint=config.OPENAI_ENDPOINT,
                       api_version=config.OPENAI_API_VERSION)


def chat_json(system: str, user: str, temperature: float = 0.0) -> dict:
    """Ask for a JSON object. The model reads and writes; code makes the decisions."""
    resp = _client().chat.completions.create(
        model=config.CHAT_DEPLOYMENT,
        temperature=temperature,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    return json.loads(resp.choices[0].message.content or "{}")


def chat_text(system: str, user: str, temperature: float = 0.2) -> str:
    resp = _client().chat.completions.create(
        model=config.CHAT_DEPLOYMENT,
        temperature=temperature,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    return (resp.choices[0].message.content or "").strip()


def embed(texts: list[str]) -> list[list[float]]:
    resp = _client().embeddings.create(model=config.EMBED_DEPLOYMENT, input=texts)
    return [d.embedding for d in resp.data]
