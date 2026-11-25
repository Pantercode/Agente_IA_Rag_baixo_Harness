"""Camada de modelos (LLM + embeddings) com interface neutra.

O grafo do agente fala só com os tipos deste módulo (Msg, ToolSpec, LLMResult),
então o provedor pode ser trocado e os testes rodam com fakes determinísticos.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

import httpx
from pydantic import BaseModel
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from core.config import settings
from core.text import keywords

T = TypeVar("T", bound=BaseModel)

# Mensagens neutras: {"role": "user", "text": ...}
#                    {"role": "model", "text": ..., "calls": [...], "raw": <conteúdo do provedor>}
#                    {"role": "tool", "results": [{"name": ..., "response": ...}]}
Msg = dict[str, Any]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema


@dataclass
class FunctionCall:
    name: str
    args: dict[str, Any]
    id: str | None = None


@dataclass
class LLMResult:
    text: str
    calls: list[FunctionCall] = field(default_factory=list)
    raw: Any = None
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""

    def as_message(self) -> Msg:
        return {
            "role": "model",
            "text": self.text,
            "calls": [{"name": c.name, "args": c.args, "id": c.id} for c in self.calls],
            "raw": self.raw,
        }


class LLM(Protocol):
    def chat(
        self,
        messages: list[Msg],
        *,
        system: str,
        tools: Sequence[ToolSpec] | None = None,
        force_text: bool = False,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> LLMResult: ...

    def structured(
        self, prompt: str, schema: type[T], *, system: str | None = None, model: str | None = None
    ) -> tuple[T, LLMResult]: ...


class Embedder(Protocol):
    dim: int

    def embed(self, texts: Sequence[str], *, task: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]: ...


def l2_normalize(v: Sequence[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def to_jsonable(obj: Any) -> Any:
    """Decimal/date/UUID -> tipos JSON (respostas de tools vão para o modelo)."""
    return json.loads(json.dumps(obj, default=str, ensure_ascii=False))


# --------------------------------------------------------------------------- Gemini


def _retryable(exc: BaseException) -> bool:
    try:
        from google.genai import errors

        if isinstance(exc, errors.APIError):
            return getattr(exc, "code", None) in (408, 429, 500, 502, 503, 504)
    except ImportError:  # pragma: no cover
        pass
    return isinstance(exc, (httpx.TimeoutException, httpx.TransportError))


_retry = retry(
    retry=retry_if_exception(_retryable),
    wait=wait_exponential_jitter(initial=1, max=20),
    stop=stop_after_attempt(5),
    reraise=True,
)


class GeminiLLM:
    def __init__(self, api_key: str) -> None:
        from google import genai

        self._client = genai.Client(api_key=api_key)

    # -- conversão de mensagens neutras -> google.genai.types.Content
    @staticmethod
    def _contents(messages: list[Msg]) -> list[Any]:
        from google.genai import types

        out: list[Any] = []
        for m in messages:
            role = m["role"]
            if role == "user":
                out.append(types.Content(role="user", parts=[types.Part.from_text(text=m["text"])]))
            elif role == "model":
                if m.get("raw") is not None:
                    out.append(m["raw"])  # preserva thought signatures do function calling
                elif m.get("text"):
                    out.append(types.Content(role="model", parts=[types.Part.from_text(text=m["text"])]))
            elif role == "tool":
                parts = [
                    types.Part.from_function_response(
                        name=r["name"], response={"result": to_jsonable(r["response"])}
                    )
                    for r in m["results"]
                ]
                out.append(types.Content(role="tool", parts=parts))
        return out

    @staticmethod
    def _result(resp: Any, model: str) -> LLMResult:
        text_parts: list[str] = []
        calls: list[FunctionCall] = []
        raw = None
        if resp.candidates:
            raw = resp.candidates[0].content
            for part in (raw.parts or []) if raw else []:
                if getattr(part, "thought", False):
                    continue
                if part.function_call:
                    calls.append(
                        FunctionCall(
                            name=part.function_call.name,
                            args=dict(part.function_call.args or {}),
                            id=getattr(part.function_call, "id", None),
                        )
                    )
                elif part.text:
                    text_parts.append(part.text)
        usage = resp.usage_metadata
        return LLMResult(
            text="".join(text_parts).strip(),
            calls=calls,
            raw=raw,
            input_tokens=(usage.prompt_token_count or 0) if usage else 0,
            output_tokens=((usage.candidates_token_count or 0) + (getattr(usage, "thoughts_token_count", 0) or 0))
            if usage
            else 0,
            model=model,
        )

    @_retry
    def chat(self, messages, *, system, tools=None, force_text=False, model=None, temperature=0.2):
        from google.genai import types

        model = model or settings.llm_model
        cfg = types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            max_output_tokens=4096,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        if tools:
            cfg.tools = [
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=t.name, description=t.description, parameters_json_schema=t.parameters
                        )
                        for t in tools
                    ]
                )
            ]
            if force_text:
                cfg.tool_config = types.ToolConfig(
                    function_calling_config=types.FunctionCallingConfig(mode="NONE")
                )
        resp = self._client.models.generate_content(
            model=model, contents=self._contents(messages), config=cfg
        )
        return self._result(resp, model)

    @_retry
    def structured(self, prompt, schema, *, system=None, model=None):
        from google.genai import types

        model = model or settings.llm_fast_model
        resp = self._client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=0,
                response_mime_type="application/json",
                response_schema=schema,
            ),
        )
        parsed = resp.parsed if isinstance(resp.parsed, schema) else schema.model_validate_json(resp.text)
        return parsed, self._result(resp, model)


class GeminiEmbedder:
    def __init__(self, api_key: str) -> None:
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self.dim = settings.embedding_dim

    @_retry
    def _batch(self, texts: list[str], task: str) -> list[list[float]]:
        from google.genai import types

        resp = self._client.models.embed_content(
            model=settings.embedding_model,
            contents=texts,
            config=types.EmbedContentConfig(task_type=task, output_dimensionality=self.dim),
        )
        # Com dimensionalidade reduzida o vetor não vem normalizado.
        return [l2_normalize(e.values) for e in resp.embeddings]

    def embed(self, texts, *, task="RETRIEVAL_DOCUMENT"):
        out: list[list[float]] = []
        texts = list(texts)
        for i in range(0, len(texts), 100):
            out.extend(self._batch(texts[i : i + 100], task))
        return out


# --------------------------------------------------------------------------- Fakes


class HashEmbedder:
    """Embeddings determinísticos por hashing de palavras (testes/CI, sem rede).

    Textos que compartilham palavras ficam próximos, o suficiente para testar
    a busca híbrida e o cache de ponta a ponta.
    """

    def __init__(self, dim: int | None = None) -> None:
        self.dim = dim or settings.embedding_dim

    def embed(self, texts, *, task="RETRIEVAL_DOCUMENT"):
        vecs = []
        for t in texts:
            v = [0.0] * self.dim
            for w in keywords(t, min_len=2) or ["vazio"]:
                h = int(hashlib.md5(w.encode()).hexdigest(), 16)
                v[h % self.dim] += 1.0 if (h >> 8) % 2 else -1.0
            vecs.append(l2_normalize(v))
        return vecs


class ScriptedLLM:
    """LLM fake: devolve respostas pré-programadas, em ordem (testes do grafo)."""

    def __init__(self, chat_results: list[LLMResult] | None = None, structured_results: list[Any] | None = None):
        self.chat_results = list(chat_results or [])
        self.structured_results = list(structured_results or [])
        self.calls: list[dict[str, Any]] = []

    def chat(self, messages, *, system, tools=None, force_text=False, model=None, temperature=0.2):
        self.calls.append({"messages": list(messages), "force_text": force_text, "tools": tools})
        if force_text:
            return LLMResult(text="Resposta final (forçada).")
        return self.chat_results.pop(0) if self.chat_results else LLMResult(text="ok")

    def structured(self, prompt, schema, *, system=None, model=None):
        value = self.structured_results.pop(0)
        return (value if isinstance(value, schema) else schema.model_validate(value)), LLMResult(text="")


# --------------------------------------------------------------------------- Fábricas


def get_llm() -> LLM:
    if settings.llm_provider == "fake":
        return ScriptedLLM()
    if settings.llm_provider == "demo":
        from core.demo_llm import DemoLLM

        return DemoLLM()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada (ou use LLM_PROVIDER=fake).")
    return GeminiLLM(settings.gemini_api_key)


def get_embedder() -> Embedder:
    if settings.embeddings_provider == "fake":
        return HashEmbedder()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada (ou use EMBEDDINGS_PROVIDER=fake).")
    return GeminiEmbedder(settings.gemini_api_key)
