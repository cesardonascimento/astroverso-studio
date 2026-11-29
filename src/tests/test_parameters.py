import pytest
from sqlalchemy import select

from app.algorithms.base import Algorithm, Parameter, ParameterChoice
from app.algorithms.corte.build_prompt import BuildCutPrompt
from app.lib.ffmpeg import RenderVerticalCut, SubtitleStyle
from app.lib.media import Segment, Word
from app.models import Event, Generation, VersionKind
from app.services.catalog import GetNetwork
from app.services.generations import InvalidRequest, ReadParameters
from tests.factories import awaiting_approval
from tests.test_ffmpeg import make_source

LEVEL = Parameter("level", "Nível", 0, kind="choice", minimum=0.1, maximum=3, step=0.05, unit=" s", custom=True,
                  choices=[ParameterChoice(0, "Desligado"), ParameterChoice(0.6, "Médio")])
SPEED = Parameter("speed", "Acelerar", 1.0, minimum=1.0, maximum=2.0, step=0.05, unit="x")
ALGORITHM = Algorithm("teste", "Teste", "", [], [], None, parameters=[SPEED, LEVEL])


def test_missing_values_use_defaults():
    assert ReadParameters().execute(ALGORITHM, {}) == {"speed": 1.0, "level": 0}


def test_reads_numbers_choices_and_custom_values():
    values = ReadParameters().execute(ALGORITHM, {"speed": "1,25", "level": "custom", "level.custom": "0.8"})
    assert values == {"speed": 1.25, "level": 0.8}
    assert ReadParameters().execute(ALGORITHM, {"level": "0.6"})["level"] == 0.6


@pytest.mark.parametrize("form", [{"speed": "3"}, {"speed": "rápido"}, {"level": "0.9"},
                                  {"level": "custom", "level.custom": "9"}])
def test_rejects_invalid_values(form):
    with pytest.raises(InvalidRequest):
        ReadParameters().execute(ALGORITHM, form)


def test_new_generation_saves_parameters(client, session):
    response = client.post("/generations", data={
        "algorithm": "corte", "input.url": "https://youtu.be/x", "network": "tiktok", "strategy.tiktok": "auto",
        "parameter.speed": "1.25"}, follow_redirects=False)
    assert response.status_code == 303
    assert session.scalars(select(Generation)).one().parameters == {"speed": 1.25}


def test_new_generation_with_invalid_parameter_shows_error(client):
    response = client.post("/generations", data={
        "algorithm": "corte", "input.url": "https://youtu.be/x", "network": "tiktok", "strategy.tiktok": "auto",
        "parameter.speed": "5"})
    assert response.status_code == 422 and "Acelerar precisa ficar entre 1 e 2" in response.text


def test_generation_page_updates_parameters_and_records_event(client, session):
    generation_id = awaiting_approval(session).generation_id
    assert 'name="parameter.speed"' in client.get(f"/generations/{generation_id}").text
    client.post(f"/generations/{generation_id}/parameters", data={"parameter.speed": "1.2"})
    session.expire_all()
    assert session.get(Generation, generation_id).parameters == {"speed": 1.2}
    assert session.scalars(select(Event).where(Event.step == "parâmetros")).one().message == "Acelerar 1x → 1.2x"


def test_prompt_tells_claude_about_speed():
    network = GetNetwork().execute("tiktok")
    generation = Generation(inputs={}, source={}, parameters={"speed": 1.5})
    prompt = BuildCutPrompt().execute(generation, network, "auto", [Word("oi", 0, 0.4)], VersionKind.INITIAL, None, None)
    assert "acelerado 1.5x" in prompt.system
    generation.parameters = {}
    assert "acelerado" not in BuildCutPrompt().execute(generation, network, "auto", [Word("oi", 0, 0.4)],
                                                      VersionKind.INITIAL, None, None).system


def test_render_speeds_up_video_and_subtitles(tmp_path):
    source = make_source(tmp_path / "source.mp4")
    words = [Word(f"palavra{i}", i * 0.5, i * 0.5 + 0.4) for i in range(40)]
    cut = RenderVerticalCut(SubtitleStyle()).execute(source, [Segment(1, 5), Segment(10, 14)], words,
                                                     tmp_path / "render", "", "auto", {}, speed=2.0)
    assert 3.6 < cut.duration < 4.4
    last_subtitle = (tmp_path / "render" / "subs.ass").read_text().strip().splitlines()[-1]
    assert last_subtitle.split(",")[2] < "0:00:04.50"
