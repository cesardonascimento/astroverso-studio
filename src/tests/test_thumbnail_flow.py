import io
import shutil
import uuid

import pytest
from PIL import Image
from sqlalchemy import select

from app.ai.claude import ClaudeUsage, StructuredResult
from app.ai.cutout import Cutout
from app.algorithms.thumbnails.shared.steps import Picks, VideoAnalysis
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
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.analyze_video.generate_structured", fake)
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.pick_takes.generate_structured", fake)
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.cutout_takes.remove_background", FakeRemover)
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
        "Vídeo", "Transcrição", "Análise", "Escolha dos quadros", "Recorte", "Composição"]
    variants = thumbnail.version.variants
    assert len(variants) == 3 and variants[0]["text"] == "olha *isso* 0"
    assert image_size(variants[0]["image_key"]) == (3840, 2160)
    assert image_size(variants[0]["preview_key"]) == (640, 360)
    assert variants[0]["takes"][0]["person_key"] and variants[0]["takes"][0]["reason"] == "olhos abertos"
    analysis_call = next(call for call in claude_calls if call[0] is VideoAnalysis)
    assert "foco na reação" in analysis_call[1] and "[0:00] palavra0" in analysis_call[1] and analysis_call[2] >= 1
    assert session.query(LlmCall).filter_by(thumbnail_id=thumbnail.id).count() == 2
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
    monkeypatch.setattr(studio_settings(), "acervo_storage", "s3")
    monkeypatch.setattr(studio_settings(), "acervo_dir", f"Studio/teste-thumbs-{uuid.uuid4().hex[:8]}")


def test_uploaded_video_goes_to_the_acervo_and_feeds_the_thumbnail(client, session, database_url, claude_calls,
                                                                  s3_acervo, tmp_path, monkeypatch):
    monkeypatch.setattr("app.algorithms.thumbnails.shared.steps.transcribe_video.transcribe_audio",
                        lambda: type("FakeWhisper", (), {"execute": lambda self, audio, language: []})())
    video = make_source(tmp_path / "meu video.mp4", seconds=12)
    response = client.post("/thumbnails", data={"source_kind": "upload", "style": "rosto-texto"},
                           files={"video": ("meu video.mp4", video.read_bytes(), "video/mp4")},
                           follow_redirects=False)
    assert response.status_code == 303
    thumbnail = session.query(Thumbnail).one()
    assert thumbnail.source["kind"] == "acervo"
    run_thumbnail_jobs(session, database_url, tmp_path / "work", thumbnail.id)
    thumbnail = session.get(Thumbnail, thumbnail.id)
    assert thumbnail.state == ThumbnailState.READY, thumbnail.last_error
    assert thumbnail.title == "meu video" and thumbnail.source["transcript_source"].startswith("whisper")
