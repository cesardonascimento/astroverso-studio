from types import SimpleNamespace

from pydantic import BaseModel

from app.ai.claude import GenerateStructured
from app.ai.claude.prices import cost_usd


class Answer(BaseModel):
    text: str


class FakeStream:
    def __init__(self, sent: dict, **kwargs):
        sent.update(kwargs)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def get_final_message(self):
        usage = SimpleNamespace(input_tokens=200, output_tokens=100, cache_creation_input_tokens=0,
                                cache_read_input_tokens=4000, server_tool_use=None)
        return SimpleNamespace(stop_reason="end_turn", usage=usage,
                               content=[SimpleNamespace(type="text", text='{"text": "ok"}')])


def test_the_system_prompt_is_cached_and_the_cache_enters_the_cost():
    sent = {}
    generator = GenerateStructured("chave-falsa", "claude-sonnet-5-5")
    generator.client = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kwargs: FakeStream(sent, **kwargs)))
    result = generator.execute("prompt fixo do sistema", "pergunta", Answer)
    assert sent["system"] == [{"type": "text", "text": "prompt fixo do sistema", "cache_control": {"type": "ephemeral"}}]
    assert result.usage.cache_read_tokens == 4000 and result.usage.cache_write_tokens == 0
    assert result.usage.cost_usd == round(200 / 1e6 * 2 + 100 / 1e6 * 10 + 4000 / 1e6 * 0.10, 5)


def test_writing_the_cache_costs_a_quarter_more_than_plain_input():
    assert cost_usd("claude-opus-5-5", 0, 0, cache_write_tokens=1_000_000) == 5.0
    assert cost_usd("claude-haiku-5-5", 0, 0, cache_read_tokens=1_000_000) == 0.01


class FakeBatches:
    def __init__(self, result_type="succeeded"):
        self.sent = []
        self.result_type = result_type
        self.polls = 0

    def create(self, requests):
        self.sent.append(requests)
        return SimpleNamespace(id="msgbatch_1", processing_status="in_progress")

    def retrieve(self, batch_id):
        self.polls += 1
        return SimpleNamespace(id=batch_id, processing_status="ended" if self.polls >= 2 else "in_progress")

    def results(self, batch_id):
        message = FakeStream({}).get_final_message()
        return iter([SimpleNamespace(custom_id="studio", result=SimpleNamespace(type=self.result_type, message=message,
                                                                                error=None))])


def test_batch_mode_waits_for_the_batch_and_pays_half_the_tokens():
    batches = FakeBatches()
    generator = GenerateStructured("chave-falsa", "claude-opus-5-5", batch=True, poll_seconds=0)
    generator.client = SimpleNamespace(messages=SimpleNamespace(batches=batches))
    result = generator.execute("sistema", "pergunta", Answer)
    params = batches.sent[0][0]["params"]
    assert result.value.text == "ok" and batches.polls == 2
    assert "fallbacks" not in params and "stream" not in params and params["system"][0]["cache_control"]
    assert result.usage.batch and result.usage.cost_usd == round((200 * 4 + 100 * 20 + 4000 * 0.20) / 1e6 / 2, 5)


def test_a_failed_batch_becomes_a_failed_call():
    import pytest

    from app.ai.claude import ClaudeCallFailed

    generator = GenerateStructured("chave-falsa", "claude-sonnet-5-5", batch=True, poll_seconds=0)
    generator.client = SimpleNamespace(messages=SimpleNamespace(batches=FakeBatches("expired")))
    with pytest.raises(ClaudeCallFailed, match="expired"):
        generator.execute("sistema", "pergunta", Answer)


def test_research_jobs_run_in_their_own_lane(session):
    from app.models import Job, JobState, Study
    from app.worker import ClaimJob, ReleaseInterruptedJobs

    study = Study(view="topics", country="BR", subjects=[], parameters={}, model="claude-sonnet-5-5", effort="medium")
    session.add(study)
    session.flush()
    session.add_all([Job(step="study", study_id=study.id), Job(step="acervo.describe")])
    session.flush()
    research = ClaimJob(session, "research").execute()
    main = ClaimJob(session, "main").execute()
    assert research.study_id == study.id and main.step == "acervo.describe"
    assert ClaimJob(session, "research").execute() is None
    assert ReleaseInterruptedJobs(session).execute() == 2
    assert {job.state for job in session.query(Job)} == {JobState.QUEUED}
