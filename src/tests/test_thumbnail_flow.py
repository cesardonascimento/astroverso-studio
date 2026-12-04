import io
import re
import shutil
import uuid

import pytest
from PIL import Image
from sqlalchemy import select

from app.ai.claude import ClaudeUsage, StructuredResult
from app.ai.cutout import Cutout
from app.ai.transcribe import Transcript
from app.algorithms.thumbnails.quadros.steps.judge_variants import Comparison, Judgement
from app.algorithms.thumbnails.shared.pick_material import MaterialPick
from app.algorithms.thumbnails.shared.steps import Picks, VariantPlan, VideoAnalysis
from app.dependencies import read_object
from app.lib.media import Word
from app.lib.youtube import Captions, VideoInfo
from app.models import Account, Job, JobState, LlmCall, Thumbnail, ThumbnailState
from app.services.settings import studio_settings
from app.services.thumbnails import CreateThumbnail, ThumbnailRequest
from app.worker import RunJob
from tests.test_ffmpeg import make_source

ANALYSIS = {"summary": "um teste", "sentiment": "surpresa", "hook": "o que acontece no fim",
            "variants": [{"text": f"olha *isso* {index}", "moments": [3.0 + index, 9.0], "reason": "curiosidade",
                          "background_query": ""} for index in range(3)]}


class FakeClaude:
    def __init__(self, calls: list, analysis: dict):
        self.calls = calls
        self.analysis = analysis

    def execute(self, system, user, output, images=None):
        self.calls.append((output, user, len(images or [])))
        if output is VideoAnalysis:
            value = VideoAnalysis.model_validate(self.analysis)
        elif output is Judgement:
            value = Judgement.model_validate({"best": 2, "verdicts": [
                {"variant": number, "legibility": 9, "focus": 8, "contrast": 8, "emotion": 8, "curiosity": 8,
                 "honesty": 9, "verdict": "boa", "fix": ""} for number in (1, 2, 3)]})
        elif output is MaterialPick:
            value = MaterialPick(option=1, reason="mostra a cena")
        elif output is VariantPlan:
            value = VariantPlan(text="revisado *agora*", moments=[7.0], reason="mais emoção", background_query="")
        else:
            value = Picks.model_validate({"picks": [{"group": 1, "option": 2, "reason": "olhos abertos"}]})
        return StructuredResult(value, ClaudeUsage("claude-sonnet-5-5", 2000, 300, 10))


class FakeDownload:
    def __init__(self, source):
        self.source = source

    def execute(self, url, directory):
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "source.mp4"
        shutil.copy(self.source, path)
        return VideoInfo(id="x", title="Vídeo de teste", channel="Canal", duration_s=20, language="pt", path=path)


class FakeCaptions:
    def execute(self, video):
        return Captions("youtube_auto:pt", [Word(f"palavra{index}", index * 0.5, index * 0.5 + 0.4)
                                            for index in range(40)])


class FakeRemover:
    def execute(self, image):
        return Cutout(image=Image.new("RGBA", (300, 400), "#00FF00"), coverage=0.4)


class Calls(list):
    analysis: dict


@pytest.fixture
def claude_calls(monkeypatch, tmp_path, test_bucket):
    calls = Calls()
    source = make_source(tmp_path / "source.mp4")
    analysis = {"value": ANALYSIS}
    fake = lambda: FakeClaude(calls, analysis["value"])
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.fetch_source.download_video",
                        lambda: FakeDownload(source))
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.transcribe_video.FetchCaptions", FakeCaptions)
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.analyze_video.thumbnail_generator", fake)
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.pick_takes.thumbnail_generator", fake)
    monkeypatch.setattr("app.algorithms.thumbnails.shared.pick_material.thumbnail_generator", fake)
    monkeypatch.setattr("app.algorithms.thumbnails.shared.plan_revision.thumbnail_generator", fake)
    monkeypatch.setattr("app.algorithms.thumbnails.quadros.steps.judge_variants.thumbnail_generator", fake)
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.cutout_takes.remove_background", FakeRemover)
    monkeypatch.setattr("app.algorithms.thumbnails.quadros.rebuild_variant.remove_background", FakeRemover)
    calls.analysis = analysis
    return calls


def run_thumbnail_jobs(session, database_url, workspace, thumbnail_id):
    while True:
        job = session.scalars(select(Job).where(Job.thumbnail_id == thumbnail_id, Job.state == JobState.QUEUED)
                              .order_by(Job.id)).first()
        if job is None:
            return
        job.attempts += 1
        session.commit()
        RunJob(database_url, workspace).execute(job.id)
        session.expire_all()


def youtube_request(**changes) -> ThumbnailRequest:
    return ThumbnailRequest(**{"source_kind": "youtube", "url": "https://youtu.be/x", "style": "rosto-texto",
                               **changes})


def image_size(key: str) -> tuple[int, int]:
    return Image.open(io.BytesIO(b"".join(read_object().execute(key).chunks))).size


def test_youtube_link_becomes_three_variants(session, database_url, claude_calls, tmp_path):
    thumbnail = CreateThumbnail(session).execute(youtube_request(instructions="foco na reação"))
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    thumbnail = session.get(Thumbnail, thumbnail.id)

    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    assert thumbnail.title == "Vídeo de teste" and thumbnail.source["transcript_source"] == "youtube_auto:pt"
    assert [event["label"] for event in thumbnail.history] == [
        "Vídeo", "Transcrição", "Análise", "Escolha dos quadros", "Recorte", "Composição", "Juiz"]
    variants = thumbnail.version.variants
    assert len(variants) == 3 and variants[0]["text"] == "olha *isso* 0"
    assert image_size(variants[0]["image_key"]) == (3840, 2160)
    assert image_size(variants[0]["preview_key"]) == (640, 360)
    assert variants[0]["takes"][0]["person_key"] and variants[0]["takes"][0]["reason"] == "olhos abertos"
    analysis_call = next(call for call in claude_calls if call[0] is VideoAnalysis)
    assert "foco na reação" in analysis_call[1] and "[0:00] palavra0" in analysis_call[1] and analysis_call[2] >= 1
    assert session.query(LlmCall).filter_by(thumbnail_id=thumbnail.id).count() == 3
    assert float(thumbnail.cost_usd) > 0


def test_channel_identity_is_copied_and_drives_the_composition(client, session, database_url, claude_calls,
                                                               tmp_path):
    response = client.post("/accounts", data={"network": "youtube", "name": "Canal", "markets": ["BR"]},
                           follow_redirects=False)
    account_id = int(response.headers["location"].rsplit("/", 1)[1])
    logo = io.BytesIO()
    Image.new("RGBA", (100, 100), "#FF0000").save(logo, "PNG")
    client.post(f"/accounts/{account_id}/thumbnails",
                data={"style": "antes-depois", "logo_position": "inferior-direito", "notes": "sempre em caixa alta"},
                files={"logo": ("logo.png", logo.getvalue(), "image/png")})
    claude_calls.analysis["value"] = {**ANALYSIS, "variants": [
        {"text": "ANTES | *DEPOIS*", "moments": [2.0, 15.0], "reason": "contraste", "background_query": ""}]}

    thumbnail = CreateThumbnail(session).execute(youtube_request(account_id=account_id, style=""))
    session.commit()
    assert thumbnail.look["logo_key"] == f"thumbnails/{thumbnail.id}/logo.png"
    assert thumbnail.look["network"] == "youtube" and thumbnail.look["style"] == "antes-depois"
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    thumbnail = session.get(Thumbnail, thumbnail.id)

    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    assert len(thumbnail.version.variants[0]["takes"]) == 2
    assert "sempre em caixa alta" in next(call for call in claude_calls if call[0] is VideoAnalysis)[1]


def test_pages_list_show_choose_and_download(client, session, database_url, claude_calls, tmp_path):
    thumbnail = CreateThumbnail(session).execute(youtube_request())
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)

    assert "Vídeo de teste" in client.get("/thumbnails").text
    page = client.get(f"/thumbnails/{thumbnail.id}").text
    assert "Variante 3" in page and "olha isso 0" in page and "O que o Claude entendeu" in page
    assert client.get(f"/thumbnails/{thumbnail.id}/v1/2.jpg?mini=1").headers["content-type"] == "image/jpeg"
    download = client.get(f"/thumbnails/{thumbnail.id}/v1/2.jpg?download=1")
    assert "attachment" in download.headers["content-disposition"]
    client.post(f"/thumbnails/{thumbnail.id}/choose", data={"variant": "2"})
    session.expire_all()
    assert session.get(Thumbnail, thumbnail.id).version.chosen == 2
    assert client.get(f"/thumbnails/{thumbnail.id}/v1/9.jpg").status_code == 404


def test_new_thumbnail_form_and_invalid_requests(client, session, test_bucket):
    page = client.get("/thumbnails/new").text
    assert "Link do YouTube" in page and "Rosto e texto" in page
    assert client.post("/thumbnails", data={"source_kind": "youtube", "url": "https://vimeo.com/1",
                                            "style": "rosto-texto"}).status_code == 422
    assert client.post("/thumbnails", data={"source_kind": "youtube", "url": "https://youtu.be/x",
                                            "style": ""}).status_code == 422
    assert client.post("/thumbnails", data={"source_kind": "acervo", "style": "rosto-texto"}).status_code == 422
    account = Account(network="youtube", name="Sem identidade", markets=["BR"])
    session.add(account)
    session.flush()
    refused = client.post("/thumbnails", data={"source_kind": "youtube", "url": "https://youtu.be/x",
                                               "account_id": str(account.id)})
    assert refused.status_code == 422 and "identidade" in refused.text
    assert session.query(Thumbnail).count() == 0

    created = client.post("/thumbnails", data={"source_kind": "youtube", "url": "https://youtu.be/x",
                                               "style": "montagem"}, follow_redirects=False)
    assert created.status_code == 303
    job = session.query(Job).filter(Job.thumbnail_id.isnot(None)).one()
    assert job.step == "fetch"


def test_failed_analysis_can_be_retried(client, session, database_url, claude_calls, tmp_path):
    claude_calls.analysis["value"] = {**ANALYSIS, "variants": []}
    thumbnail = CreateThumbnail(session).execute(youtube_request())
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    session.expire_all()
    failed = session.get(Thumbnail, thumbnail.id)
    assert failed.state == ThumbnailState.FAILED and "nenhuma variante" in failed.last_error
    assert "Tentar de novo" in client.get(f"/thumbnails/{thumbnail.id}").text

    claude_calls.analysis["value"] = ANALYSIS
    client.post(f"/thumbnails/{thumbnail.id}/retry")
    session.expire_all()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    assert session.get(Thumbnail, thumbnail.id).state == ThumbnailState.READY


@pytest.fixture
def s3_acervo(monkeypatch, test_bucket):
    monkeypatch.setattr(studio_settings(), "acervo_dir", f"Studio/teste-thumbs-{uuid.uuid4().hex[:8]}")


def test_uploaded_video_goes_to_the_acervo_and_feeds_the_thumbnail(client, session, database_url, claude_calls,
                                                                  s3_acervo, tmp_path, monkeypatch):
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.transcribe_video.transcribe_audio",
                        lambda: type("FakeWhisper", (), {"execute": lambda self, audio, language: Transcript("large-v3", [])})())
    video = make_source(tmp_path / "meu video.mp4", seconds=12)
    response = client.post("/thumbnails", data={"source_kind": "upload", "style": "rosto-texto", "urgent": "1"},
                           files={"video": ("meu video.mp4", video.read_bytes(), "video/mp4")},
                           follow_redirects=False)
    assert response.status_code == 303
    thumbnail = session.query(Thumbnail).one()
    assert thumbnail.source["kind"] == "acervo"
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    thumbnail = session.get(Thumbnail, thumbnail.id)
    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    assert thumbnail.title == "meu video" and thumbnail.source["transcript_source"].startswith("whisper")


def ready_thumbnail(session, database_url, workspace) -> Thumbnail:
    thumbnail = CreateThumbnail(session).execute(youtube_request())
    session.commit()
    run_thumbnail_jobs(session, database_url, workspace, thumbnail.id)
    session.expire_all()
    return session.get(Thumbnail, thumbnail.id)


def test_editing_a_variant_swaps_text_and_frame_without_claude(client, session, database_url, claude_calls,
                                                               tmp_path):
    thumbnail = ready_thumbnail(session, database_url, tmp_path / "work")
    first = thumbnail.version
    take = first.variants[1]["takes"][0]
    assert len(take["options"]) == 3 and take["frame_key"] == take["options"][take["option"]]["frame_key"]
    other_option = (take["option"] + 1) % 3
    client.post(f"/thumbnails/{thumbnail.id}/choose", data={"variant": "3"})
    page = client.get(f"/thumbnails/{thumbnail.id}/variants/2/edit").text
    assert "Outro momento" in page and take["options"][0]["mini_key"].rsplit("/", 1)[1] in page

    response = client.post(f"/thumbnails/{thumbnail.id}/variants/2/edit",
                           data={"takes": "1", "text": "novo *texto*", "option_0": str(other_option)},
                           follow_redirects=False)
    assert response.status_code == 303
    assert "Edição" in client.get(f"/thumbnails/{thumbnail.id}/progress").text
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    session.expire_all()
    thumbnail = session.get(Thumbnail, thumbnail.id)

    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    edited = thumbnail.version
    assert edited.version == 2 and edited.kind == "edit" and edited.chosen == 3
    assert "novo" in edited.request and "opção" in edited.request
    assert edited.variants[1]["text"] == "novo *texto*"
    assert edited.variants[1]["takes"][0]["frame_key"] == take["options"][other_option]["frame_key"]
    assert edited.variants[1]["image_key"].endswith("v2/variante-2.jpg")
    assert edited.variants[0]["image_key"] == first.variants[0]["image_key"]
    assert session.query(LlmCall).filter_by(thumbnail_id=thumbnail.id).count() == 3
    assert "Versão 2" in client.get(f"/thumbnails/{thumbnail.id}").text


def test_editing_with_another_moment_pulls_new_frames(client, session, database_url, claude_calls, tmp_path):
    thumbnail = ready_thumbnail(session, database_url, tmp_path / "work")
    shutil.rmtree(tmp_path / "work")
    client.post(f"/thumbnails/{thumbnail.id}/variants/1/edit",
                data={"takes": "1", "text": ANALYSIS["variants"][0]["text"], "moment_0": "0:05"})
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    session.expire_all()
    thumbnail = session.get(Thumbnail, thumbnail.id)
    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    take = thumbnail.version.variants[0]["takes"][0]
    assert "-v2-o" in take["frame_key"] and 4 <= take["time"] <= 6 and take["person_key"]


def test_invalid_edits_are_refused(client, session, database_url, claude_calls, tmp_path):
    thumbnail = ready_thumbnail(session, database_url, tmp_path / "work")
    url = f"/thumbnails/{thumbnail.id}/variants/1/edit"
    same = {"takes": "1", "text": ANALYSIS["variants"][0]["text"]}
    assert "nada mudou" in client.post(url, data=same).text
    assert "momento inválido" in client.post(url, data={**same, "moment_0": "abc"}).text
    assert "passa do fim" in client.post(url, data={**same, "moment_0": "9:00"}).text
    assert client.post(url, data={**same, "text": " "}).status_code == 422
    assert client.get(f"/thumbnails/{thumbnail.id}/variants/9/edit").status_code == 404
    assert client.get(f"/thumbnails/{thumbnail.id}/takes/..%2Fv1%2Fvariante-1.jpg").status_code == 404
    session.expire_all()
    assert session.get(Thumbnail, thumbnail.id).version.version == 1


def test_asking_claude_to_revise_a_variant(client, session, database_url, claude_calls, tmp_path):
    thumbnail = ready_thumbnail(session, database_url, tmp_path / "work")
    first = thumbnail.version
    url = f"/thumbnails/{thumbnail.id}/variants/1/revise"
    assert "escreva o que" in client.post(url, data={"revision": "  "}).text
    assert "Pedir ao Claude" in client.get(f"/thumbnails/{thumbnail.id}/variants/1/edit").text

    response = client.post(url, data={"revision": "use o momento da risada"}, follow_redirects=False)
    assert response.status_code == 303
    assert "Alteração com IA" in client.get(f"/thumbnails/{thumbnail.id}/progress").text
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    session.expire_all()
    thumbnail = session.get(Thumbnail, thumbnail.id)

    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    revised = thumbnail.version
    assert revised.kind == "revision" and "use o momento da risada" in revised.request
    variant = revised.variants[0]
    assert variant["text"] == "revisado *agora*" and variant["reason"] == "mais emoção"
    assert 6 <= variant["takes"][0]["time"] <= 8 and "-v2-o" in variant["takes"][0]["frame_key"]
    assert revised.variants[2]["image_key"] == first.variants[2]["image_key"]
    call = next(call for call in claude_calls if call[0] is VariantPlan)
    assert "use o momento da risada" in call[1] and "olha *isso* 0" in call[1] and call[2] >= 2
    assert session.query(LlmCall).filter_by(thumbnail_id=thumbnail.id).count() == 4


def test_the_judge_corrects_a_weak_variant_once(client, session, database_url, tmp_path, claude_calls, monkeypatch):
    from app.algorithms.thumbnails.quadros.steps import judge_variants

    weak = Judgement.model_validate({"best": 3, "verdicts": [
        {"variant": number, "legibility": 3 if number == 1 else 9, "focus": 4 if number == 1 else 8, "contrast": 8,
         "emotion": 8, "curiosity": 8, "honesty": 9, "verdict": "texto ilegível" if number == 1 else "boa",
         "fix": "texto mais curto" if number == 1 else ""} for number in (1, 2, 3)]})

    class WeakJudge(FakeClaude):
        def execute(self, system, user, output, images=None):
            if output is Comparison:
                self.calls.append((output, user, len(images or [])))
                keep = Comparison.model_validate({"choices": [{"variant": 1, "keep": keep_choice["value"],
                                                               "reason": "teste"}]})
                return StructuredResult(keep, ClaudeUsage("claude-sonnet-5-5", 2000, 300, 10))
            if output is Judgement:
                self.calls.append((output, user, len(images or [])))
                return StructuredResult(weak, ClaudeUsage("claude-sonnet-5-5", 2000, 300, 10))
            return super().execute(system, user, output, images)

    keep_choice = {"value": "after"}
    monkeypatch.setattr(judge_variants, "thumbnail_generator", lambda: WeakJudge(claude_calls, ANALYSIS))
    thumbnail = CreateThumbnail(session).execute(youtube_request())
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    thumbnail = session.get(Thumbnail, thumbnail.id)
    assert thumbnail.state == ThumbnailState.READY and thumbnail.current_version == 2
    judge_call = next(call for call in claude_calls if call[0] is Judgement)
    assert judge_call[2] == 6 and "VARIANTE 3" in judge_call[1]
    first, second = thumbnail.version.variants[:2]
    assert first["text"] == "revisado *agora*" and first["judge"]["corrected"] and first["judge"]["score"] < 7
    assert second["judge"]["score"] > 8 and thumbnail.analysis["judge"]["best"] == 3
    compare_call = next(call for call in claude_calls if call[0] is Comparison)
    assert compare_call[2] == 4 and "texto mais curto" in compare_call[1]
    page = client.get(f"/thumbnails/{thumbnail.id}").text
    assert "recomendada" in page and "corrigida" in page

    keep_choice["value"] = "before"
    again = CreateThumbnail(session).execute(youtube_request())
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work2", again.id)
    again = session.get(Thumbnail, again.id)
    assert again.current_version == 3 and "manteve a original" in again.version.request
    restored = again.version.variants[0]
    assert restored["text"] == "olha *isso* 0" and restored["judge"]["kept_original"]


def test_a_frame_without_a_person_is_not_cut_out(session, database_url, tmp_path, claude_calls, monkeypatch):
    from app.algorithms.thumbnails.shared.steps import pick_takes

    class NoPerson(FakeClaude):
        def execute(self, system, user, output, images=None):
            if output is Picks:
                value = Picks.model_validate({"picks": [{"group": 1, "option": 1, "reason": "close da nota",
                                                         "has_person": False}]})
                return StructuredResult(value, ClaudeUsage("claude-sonnet-5-5", 2000, 300, 10))
            return super().execute(system, user, output, images)

    monkeypatch.setattr(pick_takes, "thumbnail_generator", lambda: NoPerson(claude_calls, ANALYSIS))
    thumbnail = CreateThumbnail(session).execute(youtube_request())
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    thumbnail = session.get(Thumbnail, thumbnail.id)
    takes = thumbnail.analysis["takes"]
    assert thumbnail.state == ThumbnailState.READY
    assert takes[0][0]["person_key"] is None and not takes[0][0]["has_person"]
    assert takes[1][0]["person_key"] is not None


def test_the_video_frame_of_the_object_becomes_the_material(session, database_url, tmp_path, claude_calls,
                                                           monkeypatch):
    from app.algorithms.thumbnails.shared.steps import pick_takes

    analysis = {**ANALYSIS, "variants": [{**variant, "background_query": "nota", "scene": "close da nota"}
                                         for variant in ANALYSIS["variants"]]}
    analysis["variants"][0]["object_moment"] = 12.0
    analysis["variants"][1]["object_moment"] = 14.0
    claude_calls.analysis["value"] = analysis
    prompts = []

    class PicksTheObject(FakeClaude):
        def execute(self, system, user, output, images=None):
            if output is Picks:
                prompts.append(user)
                value = Picks.model_validate({"picks": [
                    {"group": 4, "option": 1, "reason": "nota nítida"},
                    {"group": 5, "option": 1, "reason": "não mostra", "shows_subject": False}]})
                return StructuredResult(value, ClaudeUsage("claude-sonnet-5-5", 2000, 300, 10))
            return super().execute(system, user, output, images)

    monkeypatch.setattr(pick_takes, "thumbnail_generator", lambda: PicksTheObject(claude_calls, analysis))
    searched = []

    class NoMaterial:
        def __init__(self, *args):
            pass

        def execute(self, query, folder, bank_query="", choose=None):
            searched.append(query)

    monkeypatch.setattr("app.algorithms.thumbnails.quadros.build_material.ResolveMaterial", NoMaterial)
    thumbnail = CreateThumbnail(session).execute(youtube_request())
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    thumbnail = session.get(Thumbnail, thumbnail.id)
    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    subjects = thumbnail.analysis["subjects"]
    assert "objetos/0" in subjects[0] and subjects[1] is None and subjects[2] is None
    assert "G4: OBJETO" in prompts[0] and "cena: close da nota" in prompts[0]
    assert thumbnail.version.variants[0]["background"] == subjects[0] and searched == ["nota", "nota"]


def test_missing_material_comes_from_the_image_api_and_is_charged(session, database_url, tmp_path, claude_calls,
                                                                  s3_acervo, monkeypatch):
    from decimal import Decimal

    from app.ai.image_api import ImageApiResult

    analysis = {**ANALYSIS, "variants": [{**variant, "background_query": "praia deserta",
                                          "image_prompt": "Photo of an empty beach"}
                                         for variant in ANALYSIS["variants"]]}
    claude_calls.analysis["value"] = analysis
    prompts = []

    class FakeApi:
        model = "gemini-nano-banana-2.1"

        def execute(self, request):
            prompts.append(request.prompt)
            return ImageApiResult(Image.new("RGB", (64, 36), "#3366FF"), self.model, Decimal("0.0504"))

    class NoMaterial:
        def __init__(self, *args):
            pass

        def execute(self, *args, **kwargs):
            return None

    monkeypatch.setattr("app.algorithms.thumbnails.quadros.build_material.ResolveMaterial", NoMaterial)
    monkeypatch.setattr("app.algorithms.thumbnails.quadros.build_material.image_api", lambda: FakeApi())
    monkeypatch.setattr("app.algorithms.thumbnails.shared.material_painters.spending_guard", lambda: None)
    thumbnail = CreateThumbnail(session).execute(youtube_request())
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    thumbnail = session.get(Thumbnail, thumbnail.id)
    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    assert len(prompts) == 1 and "No people" in prompts[0]
    background = thumbnail.version.variants[0]["background"]
    assert background.startswith("gerado/praia-deserta/praia-deserta-gemini-nano-banana-2.1-")
    calls = session.query(LlmCall).filter_by(thumbnail_id=thumbnail.id, step="image_api").all()
    assert [call.cost_usd for call in calls] == [Decimal("0.0504")]


def test_a_face_from_the_channel_bank_can_be_picked(client, session, database_url, claude_calls, s3_acervo, tmp_path,
                                                    monkeypatch):
    from app.algorithms.thumbnails.shared.steps import pick_takes
    from app.models import MediaItem, MediaState
    from app.services.acervo.acervo_path import join, open_storage

    response = client.post("/accounts", data={"network": "youtube", "name": "Canal", "markets": ["BR"]},
                           follow_redirects=False)
    account_id = int(response.headers["location"].rsplit("/", 1)[1])
    client.post(f"/accounts/{account_id}/thumbnails", data={"style": "rosto-texto", "faces_folder": " rostos/canal/ "})
    assert session.get(Account, account_id).thumbnail_style["faces_folder"] == "rostos/canal"
    photo = tmp_path / "espanto.jpg"
    Image.new("RGB", (800, 600), "#336699").save(photo)
    storage = open_storage()
    storage.upload_file.execute(photo, join(storage.root, "rostos/canal/espanto.jpg"), "image/jpeg")
    session.add(MediaItem(path="rostos/canal/espanto.jpg", kind="image", state=MediaState.DONE, title="Espanto",
                          description="", tags=[], width=800, height=600, size=photo.stat().st_size))
    session.commit()
    asked = []

    class PicksTheFace(FakeClaude):
        def execute(self, system, user, output, images=None):
            if output is Picks:
                asked.append(user)
                options = int(re.search(r"G1: [^\n]*?, (\d+) opções", user).group(1))
                value = Picks.model_validate({"picks": [{"group": 1, "option": options, "reason": "espanto"}]})
                return StructuredResult(value, ClaudeUsage("claude-sonnet-5-5", 2000, 300, 10))
            return super().execute(system, user, output, images)

    monkeypatch.setattr(pick_takes, "thumbnail_generator", lambda: PicksTheFace(claude_calls, ANALYSIS))
    thumbnail = CreateThumbnail(session).execute(youtube_request(account_id=account_id, style=""))
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    thumbnail = session.get(Thumbnail, thumbnail.id)
    takes = thumbnail.analysis["takes"]
    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    assert "banco de rostos" in asked[0] and "foto 1: Espanto" in asked[0]
    assert takes[0][0]["face"] == "rostos/canal/espanto.jpg" and takes[1][0]["face"] is None


def test_ab_test_results_become_channel_lessons_in_the_next_brief(client, session, database_url, claude_calls,
                                                                 tmp_path, monkeypatch):
    from app.services.thumbnails import learn_from_ab_tests
    from app.services.thumbnails.learn_from_ab_tests import Lessons

    response = client.post("/accounts", data={"network": "youtube", "name": "Canal", "markets": ["BR"]},
                           follow_redirects=False)
    account_id = int(response.headers["location"].rsplit("/", 1)[1])
    client.post(f"/accounts/{account_id}/thumbnails", data={"style": "rosto-texto"})
    thumbnail = CreateThumbnail(session).execute(youtube_request(account_id=account_id, style=""))
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    page = client.get(f"/thumbnails/{thumbnail.id}").text
    assert "Teste A/B do YouTube" in page
    bad = client.post(f"/thumbnails/{thumbnail.id}/ab-test", data={"share_1": "70", "share_2": "10"},
                      follow_redirects=False)
    assert bad.status_code == 303 and "ab_test" not in session.get(Thumbnail, thumbnail.id).analysis
    client.post(f"/thumbnails/{thumbnail.id}/ab-test", data={"share_1": "62,5", "share_2": "37.5", "share_3": ""})
    session.expire_all()
    assert session.get(Thumbnail, thumbnail.id).analysis["ab_test"]["shares"] == {"1": 62.5, "2": 37.5}
    job = session.query(Job).filter(Job.step == "learn_thumbnail_ab").one()
    asked = []

    class Teacher:
        def execute(self, system, user, output, images=None):
            asked.append((user, len(images)))
            value = Lessons.model_validate({"lessons": [{"lesson": "Pergunta curta vence afirmação", "tests": 1}],
                                            "reasoning": "a variante com pergunta levou 62,5%"})
            return StructuredResult(value, ClaudeUsage("claude-sonnet-5-5", 3000, 200, 10))

    monkeypatch.setattr(learn_from_ab_tests, "thumbnail_generator", lambda: Teacher())
    RunJob(database_url, tmp_path / "work").execute(job.id)
    session.expire_all()
    assert session.get(Job, job.id).state == JobState.DONE, session.get(Job, job.id).last_error
    assert "62.5% do tempo de exibição (vencedora)" in asked[0][0] and asked[0][1] == 2
    lessons = session.get(Account, account_id).thumbnail_style["lessons"]
    assert lessons["items"] == [{"lesson": "Pergunta curta vence afirmação", "tests": 1}] and lessons["tests"] == 1
    assert "Pergunta curta vence afirmação" in client.get(f"/accounts/{account_id}/thumbnails").text
    claude_calls.clear()
    second = CreateThumbnail(session).execute(youtube_request(account_id=account_id, style=""))
    session.commit()
    run_thumbnail_jobs(session, database_url, tmp_path / "work2", second.id)
    brief = next(call for call in claude_calls if call[0] is VideoAnalysis)[1]
    assert "LIÇÕES DOS TESTES A/B DO CANAL" in brief and "Pergunta curta vence afirmação (1 teste(s))" in brief
