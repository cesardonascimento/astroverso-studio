import base64
import json
import time
from dataclasses import dataclass, field
from typing import Callable, Generic, TypeVar

import anthropic
from pydantic import BaseModel

from app.ai.claude.prices import cost_usd, is_long_prompt
from app.ai.claude.strict_schema import BuildStrictSchema

T = TypeVar("T", bound=BaseModel)


class ClaudeRefusal(RuntimeError):
    pass


@dataclass
class ClaudeUsage:
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    duration_ms: int = 0
    error: str | None = None
    web_searches: int = 0
    web_fetches: int = 0
    long_input_tokens: int = 0
    long_output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    batch: bool = False

    @property
    def cost_usd(self) -> float:
        return cost_usd(self.model, self.input_tokens, self.output_tokens, self.web_searches,
                        self.long_input_tokens, self.long_output_tokens, self.cache_write_tokens,
                        self.cache_read_tokens, self.batch)


@dataclass
class WebSearch:
    max_uses: int
    country: str = ""
    max_pages: int = 0
    max_page_tokens: int = 20000


@dataclass
class ImageInput:
    data: bytes
    media_type: str = "image/jpeg"


@dataclass
class WebSource:
    url: str
    title: str


@dataclass
class StructuredResult(Generic[T]):
    value: T
    usage: ClaudeUsage
    sources: list[WebSource] = field(default_factory=list)


MAX_CONTINUATIONS = 5
MODELS_WITH_FALLBACK = ("claude-fable-", "claude-opus-5", "claude-sonnet-5-5")


PERMANENT_ERRORS = (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.BadRequestError,
                    anthropic.NotFoundError, ClaudeRefusal)


class SpendingPaused(RuntimeError):
    pass


class BatchFailed(RuntimeError):
    pass


class ClaudeCallFailed(RuntimeError):
    def __init__(self, message: str, usage: ClaudeUsage, permanent: bool = False):
        super().__init__(message)
        self.usage = usage
        self.permanent = permanent


class GenerateStructured(Generic[T]):
    def __init__(self, api_key: str, model: str, effort: str = "high", max_tokens: int = 32000, batch: bool = False,
                 poll_seconds: float = 30, max_wait_seconds: float = 25 * 3600,
                 guard: Callable[[], None] | None = None):
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=4)
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens
        self.batch = batch
        self.poll_seconds = poll_seconds
        self.max_wait_seconds = max_wait_seconds
        self.guard = guard

    def execute(self, system: str, user: str, output: type[T], web_search: WebSearch | None = None,
                images: list[ImageInput] | None = None) -> StructuredResult[T]:
        if self.guard:
            self.guard()
        usage = ClaudeUsage(model=self.model, batch=self.batch)
        sources: dict[str, WebSource] = {}
        started = time.monotonic()
        try:
            messages = [{"role": "user", "content": self._content(user, images or [])}]
            for _ in range(MAX_CONTINUATIONS):
                response = self._request(system, messages, output, web_search)
                self._count(response, usage, sources)
                if response.stop_reason != "pause_turn":
                    break
                messages.append({"role": "assistant", "content": self._replayable(response.content)})
            value = self._parse(response, output)
        except Exception as error:
            usage.duration_ms = int((time.monotonic() - started) * 1000)
            usage.error = repr(error)[:2000]
            raise ClaudeCallFailed(self._describe(error), usage, isinstance(error, PERMANENT_ERRORS)) from error
        usage.duration_ms = int((time.monotonic() - started) * 1000)
        return StructuredResult(value=value, usage=usage, sources=list(sources.values()))

    def _request(self, system: str, messages: list, output: type[T], web_search: WebSearch | None):
        params = {"model": self.model, "max_tokens": self.max_tokens, "messages": messages,
                  "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                  "output_config": {"effort": self.effort,
                                    "format": {"type": "json_schema", "schema": BuildStrictSchema().execute(output)}}}
        if web_search:
            params["tools"] = self._web_tools(web_search)
        if self.batch:
            return self._run_batch(params)
        extra = {}
        if self.model.startswith(MODELS_WITH_FALLBACK):
            extra["extra_headers"] = {"anthropic-beta": "server-side-fallback-2026-07-01"}
            extra["extra_body"] = {"fallbacks": "default"}
        with self.client.messages.stream(**params, **extra) as stream:
            return stream.get_final_message()

    def _run_batch(self, params: dict):
        batch = self.client.messages.batches.create(requests=[{"custom_id": "studio", "params": params}])
        waited = 0.0
        while batch.processing_status != "ended":
            if waited >= self.max_wait_seconds:
                self.client.messages.batches.cancel(batch.id)
                raise BatchFailed(f"a Batch {batch.id} não terminou em {self.max_wait_seconds / 3600:.0f} h")
            time.sleep(self.poll_seconds)
            waited += self.poll_seconds
            batch = self.client.messages.batches.retrieve(batch.id)
        entry = next(iter(self.client.messages.batches.results(batch.id)), None)
        if entry is None:
            raise BatchFailed(f"a Batch {batch.id} terminou sem resultado")
        if entry.result.type != "succeeded":
            detail = getattr(getattr(entry.result, "error", None), "error", None)
            raise BatchFailed(f"a Batch {batch.id} terminou como {entry.result.type}: {detail}")
        return entry.result.message

    def _replayable(self, content: list) -> list:
        if not self.batch:
            return content
        return [block.model_dump(mode="json", exclude_none=True) for block in content]

    def _content(self, user: str, images: list[ImageInput]) -> str | list[dict]:
        if not images:
            return user
        blocks = [{"type": "image", "source": {"type": "base64", "media_type": image.media_type,
                                               "data": base64.standard_b64encode(image.data).decode()}}
                  for image in images]
        return [*blocks, {"type": "text", "text": user}]

    def _web_tools(self, web_search: WebSearch) -> list[dict]:
        search = {"type": "web_search_20260209", "name": "web_search", "max_uses": web_search.max_uses}
        if web_search.country:
            search["user_location"] = {"type": "approximate", "country": web_search.country}
        if not web_search.max_pages:
            return [search]
        fetch = {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": web_search.max_pages,
                 "max_content_tokens": web_search.max_page_tokens}
        return [search, fetch]

    def _count(self, response, usage: ClaudeUsage, sources: dict[str, WebSource]) -> None:
        usage.input_tokens += response.usage.input_tokens
        usage.output_tokens += response.usage.output_tokens
        written = getattr(response.usage, "cache_creation_input_tokens", 0) or 0
        read = getattr(response.usage, "cache_read_input_tokens", 0) or 0
        usage.cache_write_tokens += written
        usage.cache_read_tokens += read
        if is_long_prompt(self.model, response.usage.input_tokens + written + read):
            usage.long_input_tokens += response.usage.input_tokens
            usage.long_output_tokens += response.usage.output_tokens
        server_tools = getattr(response.usage, "server_tool_use", None)
        usage.web_searches += getattr(server_tools, "web_search_requests", 0) or 0
        usage.web_fetches += getattr(server_tools, "web_fetch_requests", 0) or 0
        for block in response.content:
            if block.type == "web_search_tool_result" and isinstance(block.content, list):
                for result in block.content:
                    sources.setdefault(result.url, WebSource(url=result.url, title=result.title or result.url))
            if block.type == "web_fetch_tool_result" and getattr(block.content, "type", "") == "web_fetch_result":
                url = block.content.url
                title = getattr(getattr(block.content, "content", None), "title", None) or url
                sources.setdefault(url, WebSource(url=url, title=title))

    def _describe(self, error: Exception) -> str:
        if isinstance(error, anthropic.AuthenticationError):
            return "a chave da API do Claude foi recusada (confira ANTHROPIC_API_KEY no .env)"
        if isinstance(error, anthropic.PermissionDeniedError):
            return "a chave da API do Claude não tem permissão para este modelo"
        return str(error)

    def _parse(self, response, output: type[T]) -> T:
        if response.stop_reason == "refusal":
            raise ClaudeRefusal(f"o modelo recusou: {getattr(response, 'stop_details', None)}")
        if response.stop_reason == "max_tokens":
            raise RuntimeError("resposta cortada por max_tokens")
        text = next(block.text for block in reversed(response.content) if block.type == "text")
        return output.model_validate(json.loads(text))
