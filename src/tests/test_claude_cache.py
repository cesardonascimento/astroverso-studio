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
