import json
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.claude import ClaudeCallFailed, WebSearch
from app.config import CONTENT_DIR
from app.dependencies import provider_assistant, provider_sample, search_provider
from app.lib.content import ReadMarkdown
from app.lib.media_providers import KINDS, ProviderHit, ProviderSearchFailed
from app.models import MediaProvider
from app.services.costs import RecordLlmCall
from app.services.media_providers.provider_form import InvalidProvider, ProviderForm
from app.services.media_providers.provider_spec_for import spec_from_form

ASSIST_STEP = "media_provider.assist"
FIX_STEP = "media_provider.fix"
TEST_QUERIES = {"video": "nature", "image": "nature", "audio": "rain"}


class KindSuggestion(BaseModel):
    kind: Literal["video", "image", "audio"]
    url: str
    results: str
    id: str
    download: str
    preview: str
    clip: str
    title: str
    author: str
    width: str
    height: str
    duration: str
    page: str


class ProviderSuggestion(BaseModel):
    auth_in: Literal["header", "query"]
    auth_name: str
    auth_format: str
    kinds: list[KindSuggestion]
    notes: str


class KindsFix(BaseModel):
    kinds: list[KindSuggestion]


@dataclass
class Suggestion:
    form: ProviderForm
    notes: str = ""
    hits: list[ProviderHit] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


class SuggestMediaProvider:
    def __init__(self, session: Session):
        self.session = session

    def execute(self, form: ProviderForm, docs_url: str, provider_id: int | None = None) -> Suggestion:
        if not docs_url.startswith(("https://", "http://")):
            raise InvalidProvider("Informe o link da documentação da API (https://...).")
        saved = self.session.get(MediaProvider, provider_id) if provider_id else None
        system = ReadMarkdown().execute(CONTENT_DIR / "media_providers" / "assist.md").body
        user = f"Banco: {form.name or 'sem nome'}\nDocumentação: {docs_url}"
        try:
            result = provider_assistant().execute(system, user, ProviderSuggestion,
                                                  web_search=WebSearch(max_uses=3, max_pages=4))
        except ClaudeCallFailed as error:
            RecordLlmCall(self.session).execute(None, ASSIST_STEP, error.usage)
            raise
        RecordLlmCall(self.session).execute(None, ASSIST_STEP, result.usage)
        suggestion = result.value
        filled = ProviderForm(form.name, form.api_key, suggestion.auth_in, suggestion.auth_name,
                              suggestion.auth_format, self._kinds_json(suggestion.kinds), form.active)
        answer = Suggestion(filled, suggestion.notes)
        if not (form.api_key.strip() or saved):
            answer.problems.append("Sem a chave, não deu para testar a busca.")
            return answer
        try:
            failures = self._test(answer, saved)
            if failures:
                self._fix(answer, saved, system, failures)
        except InvalidProvider as error:
            answer.problems.append(str(error))
        except ClaudeCallFailed as error:
            RecordLlmCall(self.session).execute(None, FIX_STEP, error.usage)
            answer.problems.append(f"A correção falhou: {error}")
        return answer

    def _test(self, answer: Suggestion, saved: MediaProvider | None) -> dict[str, str]:
        answer.hits, answer.problems = [], []
        spec = spec_from_form(answer.form, saved)
        failures = {}
        for kind in spec.kinds:
            try:
                hits = search_provider().execute(spec, kind, TEST_QUERIES[kind], per_page=4)
            except ProviderSearchFailed as error:
                failures[kind] = str(error)
                continue
            if not hits:
                failures[kind] = "a busca voltou sem resultados com id e link"
            elif not answer.hits:
                answer.hits = hits
        answer.problems = [f"{kind}: {problem}" for kind, problem in failures.items()]
        return failures

    def _fix(self, answer: Suggestion, saved: MediaProvider | None, system: str, failures: dict[str, str]) -> None:
        spec = spec_from_form(answer.form, saved)
        samples = {}
        for kind in failures:
            try:
                samples[kind] = provider_sample().execute(spec, kind, TEST_QUERIES[kind])
            except ProviderSearchFailed:
                continue
        if not samples:
            return
        user = "\n\n".join([f"Cadastro atual:\n{answer.form.kinds}",
                            *(f"Tipo {kind} falhou ({failures[kind]}). Resposta real da API:\n{sample}"
                              for kind, sample in samples.items()),
                            "Devolva os tipos que falharam, corrigidos pela resposta real."])
        result = provider_assistant().execute(system, user, KindsFix)
        RecordLlmCall(self.session).execute(None, FIX_STEP, result.usage)
        kinds = json.loads(answer.form.kinds)
        for fixed in result.value.kinds:
            if fixed.kind in samples:
                kinds[fixed.kind] = self._kind_dict(fixed)
        answer.form.kinds = json.dumps(kinds, indent=2, ensure_ascii=False)
        self._test(answer, saved)

    def _kinds_json(self, kinds: list[KindSuggestion]) -> str:
        ordered = sorted(kinds, key=lambda item: KINDS.index(item.kind))
        return json.dumps({item.kind: self._kind_dict(item) for item in ordered}, indent=2, ensure_ascii=False)

    def _kind_dict(self, item: KindSuggestion) -> dict[str, str]:
        return {name: value for name, value in item.model_dump(exclude={"kind"}).items() if value}
