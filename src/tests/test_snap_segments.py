from app.algorithms.corte.build_prompt import BuildCutPrompt
from app.algorithms.corte.snap_segments import SnapSegments
from app.lib.media import Word
from app.models import Generation, VersionKind
from app.services.catalog import GetNetwork

GLUED = [Word("em", 521.08, 521.28), Word("você", 521.28, 521.60), Word("mesmo.", 521.60, 522.52),
         Word("E", 522.52, 522.56), Word("aí,", 522.56, 523.28), Word("e", 523.28, 523.36)]


def test_end_does_not_reach_the_next_glued_word():
    segment = SnapSegments().execute([{"start": 521.08, "end": 522.52}], GLUED, 1000)[0]
    assert segment["end"] == 522.52 and segment["text"] == "em você mesmo."


def test_start_does_not_reach_the_previous_glued_word():
    segment = SnapSegments().execute([{"start": 523.28, "end": 523.4}], GLUED, 1000)[0]
    assert segment["start"] == 523.28


def test_padding_stays_when_there_is_silence_around():
    words = [Word("antes.", 1.0, 1.5), Word("frase", 3.0, 3.4), Word("completa.", 3.4, 4.0), Word("depois", 6.0, 6.5)]
    segment = SnapSegments().execute([{"start": 3.0, "end": 6.0}], words, 1000)[0]
    assert (segment["start"], segment["end"]) == (2.9, 4.25)


WORDS = [Word("isso", 0.0, 0.4), Word("é", 0.4, 0.6), Word("uma", 0.6, 0.8), Word("frase", 0.8, 1.2),
         Word("que", 1.2, 1.4), Word("termina", 1.4, 1.9), Word("aqui.", 1.9, 2.3), Word("Outra", 2.3, 2.7)]


def test_claude_segments_are_extended_to_the_end_of_the_sentence():
    segment = SnapSegments().execute([{"start": 0.0, "end": 0.8}], WORDS, 1000, complete_sentences=True)[0]
    assert segment["text"].endswith("termina aqui.") and segment["end"] == 2.3


def test_manual_segments_are_not_extended():
    segment = SnapSegments().execute([{"start": 0.0, "end": 0.8}], WORDS, 1000)[0]
    assert segment["text"] == "isso é uma"


def test_extension_gives_up_when_the_sentence_is_too_long():
    words = [Word("sem", 0.0, 0.4), Word("fim", 0.4, 0.8), *[Word("palavra", 1 + i, 1.5 + i) for i in range(6)],
             Word("fim.", 7.0, 7.4)]
    segment = SnapSegments().execute([{"start": 0.0, "end": 1.0}], words, 1000, complete_sentences=True)[0]
    assert segment["text"] == "sem fim"


def test_prompt_treats_duration_as_a_target_with_margin():
    network = GetNetwork().execute("tiktok")
    prompt = BuildCutPrompt().execute(Generation(inputs={}, source={}, parameters={}), network, "auto",
                                      [Word("oi", 0, 0.4)], VersionKind.INITIAL, None, None)
    assert f"pode ficar entre {network.min_duration_s * 0.85:.0f} e {network.max_duration_s * 1.15:.0f}" in prompt.system
    assert "nunca num conectivo solto" in prompt.system
