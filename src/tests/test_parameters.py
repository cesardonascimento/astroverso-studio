import json

import pytest
from sqlalchemy import select

from app.algorithms.base import Algorithm, Parameter, ParameterChoice
from app.algorithms.corte.build_prompt import BuildCutPrompt
from app.algorithms.corte.files import transcript_key
from app.algorithms.corte.remove_silences import RemoveSilences
from app.dependencies import upload_file
from app.lib.ffmpeg import RenderVerticalCut, SubtitleStyle
from app.lib.media import Segment, Word
from app.models import Event, Generation, VersionKind
from app.services.catalog import GetNetwork
from app.services.generations import InvalidRequest, ReadParameters
from tests.factories import awaiting_approval
from tests.test_ffmpeg import make_source
from tests.test_web_result import done_output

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
    assert session.scalars(select(Generation)).one().parameters == {"speed": 1.25, "remove_silences": 0}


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
    assert session.get(Generation, generation_id).parameters == {"speed": 1.2, "remove_silences": 0}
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


def test_approval_card_and_rerender_form_show_parameters(client, session, test_bucket, tmp_path):
    output = awaiting_approval(session)
    page = client.get(f"/generations/{output.generation_id}").text
    assert f'id="approve-{output.id}-remove_silences"' in page and "Personalizado" in page
    done = done_output(session, tmp_path)
    assert f'id="rerender-{done.id}-speed"' in client.get(f"/generations/{done.generation_id}").text


def test_custom_value_is_shown_as_custom(client, session):
    output = awaiting_approval(session)
    output.generation.parameters = {"remove_silences": 0.8}
    session.commit()
    page = client.get(f"/generations/{output.generation_id}").text
    assert "choice: 'custom'" in page and 'value="0.8"' in page


def test_approving_with_parameters_updates_generation(client, session, test_bucket, tmp_path):
    output = awaiting_approval(session)
    transcript = tmp_path / "transcript.json"
    transcript.write_text(json.dumps([Word(f"palavra{i}.", i * 0.5, i * 0.5 + 0.4).to_dict() for i in range(40)]))
    upload_file().execute(transcript, transcript_key(output.generation_id))
    client.post(f"/outputs/{output.id}/approve", data={
        "title": "Título", "hook_text": "olha isso", "caption": "legenda", "hashtags": "#a #b",
        "segment_start": ["1.9", "9.9"], "segment_end": ["6.25", "14.25"],
        "parameter.speed": "1.1", "parameter.remove_silences": "custom", "parameter.remove_silences.custom": "0.5"})
    session.expire_all()
    generation = session.get(Generation, output.generation_id)
    assert generation.parameters == {"speed": 1.1, "remove_silences": 0.5}
    assert generation.outputs[0].state == "RENDERING"


def test_form_without_parameters_keeps_current_values(client, session):
    output = awaiting_approval(session)
    output.generation.parameters = {"speed": 1.3, "remove_silences": 0.6}
    session.commit()
    client.post(f"/outputs/{output.id}/approve", data={"title": "Título"})
    session.expire_all()
    assert session.get(Generation, output.generation_id).parameters == {"speed": 1.3, "remove_silences": 0.6}


def test_rerender_applies_new_parameters(client, session, test_bucket, tmp_path):
    output = done_output(session, tmp_path)
    client.post(f"/outputs/{output.id}/rerender", data={"layout": "auto", "subtitle_preset": "padrao",
                                                        "parameter.remove_silences": "0.35"})
    session.expire_all()
    generation = session.get(Generation, output.generation_id)
    assert generation.parameters["remove_silences"] == 0.35 and generation.outputs[0].state == "RENDERING"
    assert "Limpar silêncios Desligado → Forte" in [event.message for event in generation.events]


def test_prompt_tells_claude_about_silences():
    generation = Generation(inputs={}, source={}, parameters={"remove_silences": 0.6})
    prompt = BuildCutPrompt().execute(generation, GetNetwork().execute("tiktok"), "auto", [Word("oi", 0, 0.4)],
                                      VersionKind.INITIAL, None, None)
    assert "pausas acima de 0.6 s" in prompt.system


def test_remove_silences_off_keeps_segments():
    segments = [Segment(0, 5)]
    assert RemoveSilences().execute(segments, [Word("a", 0, 1), Word("b", 3, 4)], 0) == segments


def test_remove_silences_cuts_long_pauses_with_padding():
    words = [Word("a", 1.0, 1.5), Word("b", 1.6, 2.0), Word("c", 3.0, 3.5), Word("d", 3.7, 4.0)]
    pieces = RemoveSilences().execute([Segment(0.0, 6.0)], words, 0.6)
    assert [(round(piece.start, 2), round(piece.end, 2)) for piece in pieces] == [(0.88, 2.12), (2.88, 4.12)]


def test_remove_silences_keeps_short_pauses_and_segment_borders():
    words = [Word("a", 1.0, 1.5), Word("b", 1.9, 2.4)]
    assert RemoveSilences().execute([Segment(0.9, 2.5)], words, 0.6) == [Segment(0.9, 2.5)]
